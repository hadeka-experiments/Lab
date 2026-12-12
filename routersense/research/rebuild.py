"""Reproduce the RSSI benchmark. Requires only Python 3.8+ and awk.
Use with a local checkout of the BUET team's public research data, or
--extracted with only device_timestamp_us,rssi pairs (headerless).
"""
import argparse, csv, hashlib, json, os, subprocess
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HERE = ROOT/'research'
def run(file, lines, **options):
    args = ['awk']
    for k,v in options.items():
        args.extend(['-v', f'{k}={v}'])
    env = dict(os.environ, LC_ALL='C')
    return subprocess.run(args+['-f', str(ROOT/file)], input=lines, text=True,
                          capture_output=True,check=True, env=env).stdout

def read(path, extracted):
    with path.open(newline='') as file:
        if extracted:
            for row in csv.reader(file):
                yield int(row[0]),int(row[1])
        else:
            for row in csv.DictReader(file):
                yield int(row['device_timestamp_us']),int(row['rssi'])

def load(base, extracted, include_test):
    recordings=[]
    with (HERE/'sources.csv').open(newline='') as f:
        for row in csv.DictReader(f):
            if not include_test and row['split']=='test': continue
            name = Path(row['path']).name
            path = base / (name if extracted else row['path'])
            data = list(read(path,extracted))
            digest = hashlib.sha256(''.join(f'{t},{r}\n' for t,r in data).encode()).hexdigest()
            if digest!=row['pair_sha256']: raise ValueError(f'Different data in {name}')
            start = data[0][0]
            stream = ''.join(f'{(t-start)/1000:.3f} {r}\n' for t,r in data)
            # At the end of the recording, score only windows with >=3.5 s observed.
            windows = run('features.awk',stream).splitlines()
            if (data[-1][0]-start)%4_000_000<3_500_000: windows=windows[:-1]
            recordings.append((row,windows))
    return recordings

def measure(data,model):
    outcomes = {}
    for split in ['train','val','test']:
        recs=[(r,ws) for r,ws in data if r['split']==split]
        if not recs: continue
        c=Counter(); by=Counter(); groups={}
        for row,windows in recs:
            y=int(row['label']=='moving')
            pred=run('score.awk','\n'.join(windows)+'\n',model=model).splitlines()
            assert len(pred)==len(windows)
            key=Path(row['path']).stem
            cnt=Counter()
            for line in pred:
                state=line.split()[1]
                if state=='UNKNOWN': metric='abstain_move' if y else 'abstain_quiet'
                elif state=='MOTION_LIKE': metric='tp' if y else 'fp'
                else: metric='fn' if y else 'tn'
                c[metric]+=1
                cnt[metric]+=1
                by[row['label']]+=1
            groups[key]=dict(cnt)
        pos=c['tp']+c['fn']+c['abstain_move']
        neg=c['tn']+c['fp']+c['abstain_quiet']
        outcomes[split]=dict(files=len(recs),sessions=len({r['session'] for r,_ in recs}),
              samples=sum(int(r['pairs']) for r,_ in recs), windows=pos+neg, labels=dict(by),
              counts={k:c[k] for k in 'tn fp fn tp abstain_quiet abstain_move'.split()},
              accuracy_with_abstentions_as_errors=(c['tp']+c['tn'])/(pos+neg),
              balanced_accuracy_with_abstentions_as_errors=.5*(c['tp']/pos+c['tn']/neg),
              movement_recall=c['tp']/pos,quiet_recall=c['tn']/neg,
              coverage=1-(c['abstain_quiet']+c['abstain_move'])/(pos+neg), per_recording=groups)
    return outcomes

def baseline(data):
    # Pick a single log(1+standard deviation) threshold on the training split.
    examples=[(r['split'],int(r['label']=='moving'),float(w.split()[3]) if w.split()[1]=='OK' else None)
              for r,windows in data for w in windows]
    levels=sorted({v for s,y,v in examples if s=='train' and v is not None})
    def evaluate(split,cut):
        sub=[(y,v) for s,y,v in examples if s==split]
        count=[sum(yy==j for yy,v in sub) for j in (0,1)]
        hits=[sum(y==j and v is not None and int(v>=cut)==j for y,v in sub) for j in (0,1)]
        return dict(correct=sum(hits),windows=sum(count),accuracy=sum(hits)/sum(count),
                    balanced_accuracy=sum(a/b for a,b in zip(hits,count))/2)
    thresholds=[(u+v)/2 for u,v in zip(levels,levels[1:])]
    cut=max(thresholds,key=lambda t:evaluate('train',t)['balanced_accuracy'])
    return {s:dict(log1p_sd_threshold=cut,**evaluate(s,cut)) for s in sorted(set(r[0] for r in examples))}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path);p.add_argument('--extracted',action='store_true')
    p.add_argument('--test',action='store_true',help='Also evaluate the held-out test split')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    data=load(a.data,a.extracted,a.test)
    lines=[]
    for row,windows in data:
        if row['split']!='train': continue
        for w in windows:
            f=w.split()
            if f[1]=='OK': lines.append(str(int(row['label']=='moving'))+' '+' '.join(f[3:9]))
    model=run('learn.awk','\n'.join(lines)+'\n')
    a.out.mkdir(exist_ok=True,parents=True)
    path=a.out/'reference.model'
    path.write_text(model)
    print(model.strip())
    results=measure(data,path)
    for s,b in baseline(data).items(): results[s]['single_feature_baseline']=b
    (a.out/'benchmark.json').write_text(json.dumps(results,indent=2)+'\n')
    for s,out in results.items(): print(s,{k:v for k,v in out.items() if k!='per_recording'})
if __name__=='__main__': main()
