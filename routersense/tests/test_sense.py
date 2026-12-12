"""Offline Linux tests, including control flow with synthetic radio fixtures.
These tests are independent of the measured-data benchmark and require no router.
"""
import json, os, shutil, subprocess, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
def call(*cmd, data='', ok=True, env=None):
    p=subprocess.run(cmd,input=data,capture_output=True,text=True,env=env,timeout=20)
    if ok and p.returncode:
        raise AssertionError((p.stdout,p.stderr,p.returncode))
    if not ok and p.returncode==0: raise AssertionError('Expected failure: '+p.stdout)
    return p.stdout+p.stderr
def wave(dynamic=True, t0=0):
    return ''.join(f'{100*i+t0},{-50+(i%5)*3 if dynamic else -50}\n' for i in range(40))
def feature(data):
    return call('awk','-f',ROOT/'features.awk',data=data)
def score(data, extra=()):
    return call('awk','-v','model='+str(ROOT/'reference.model'),*extra,'-f',ROOT/'score.awk',data=feature(data))

class ModelTests(unittest.TestCase):
    def test_two_states(self):
        s=score(wave(False)+wave(True,4000))
        self.assertIn('0 QUIET_LIKE',s);self.assertIn('1 MOTION_LIKE',s)
    def test_no_input(self): self.assertIn('UNKNOWN - 0 sparse',score(''))
    def test_one_bin_only(self):
        self.assertIn('UNKNOWN - 1 sparse',score(''.join(f'{i} -50\n' for i in range(40))))
    def test_high_rate_duplicates(self):
        d=''.join(f'{20*i},-43\n' for i in range(200))
        self.assertEqual(feature(d),feature(wave(False).replace('-50','-43')))
    def test_no_crossing_windows(self):
        self.assertIn('1 UNKNOWN - 0 sparse',score(wave(False)+wave(True,8000)))
    def test_gap(self):
        s=wave().splitlines();del s[7:16]
        self.assertIn('gap',score('\n'.join(s)))
    def test_bad_value(self): self.assertIn('range',score(wave().replace('-50','0',1)))
    def test_bad_fmt(self): self.assertIn('format',score(wave()+'noisy\n'))
    def test_time(self): self.assertIn('time',score(wave()+'100 -53\n'))
    def test_too_short(self): self.assertIn('short',score('\n'.join(wave().splitlines()[:33])))
    def test_shift(self): self.assertIn('level_shift',score(wave(),('-v','lo=-80','-v','hi=-71')))
    def test_min_counts(self):
        call('awk','-f',ROOT/'learn.awk',data='0 0 0 0 0 0 0\n'*9,ok=False)
    def test_baseline(self):
        data=json.loads((ROOT/'research'/'benchmark.json').read_text())
        self.assertEqual(sum(v['samples'] for v in data.values()),192163)
        self.assertEqual(data['test']['counts']['tp']+data['test']['counts']['tn'],280)
        self.assertEqual(data['test']['windows'],291)
    def test_stale_packet(self):
        d='rx packets: 12\ninactive time: 400 ms\nsignal: -60 dBm\n'
        call('awk','-v','mode=station','-f',ROOT/'radio.awk',data=d,ok=False)
        d=d.replace('400 ms','15 ms').replace('-60 dBm','-60 [-67, -60] dBm')
        self.assertEqual(call('awk','-v','mode=station','-f',ROOT/'radio.awk',data=d),'12 -60\n')
    def test_bad_gate(self):
        d='0 0 QUIET_LIKE 0.1 39 ok\n'*12+'1 0 MOTION_LIKE 0.9 39 ok\n'*9+'1 0 UNKNOWN - 2 sparse\n'*3
        call('awk','-f',ROOT/'gate.awk',data=d,ok=False)
    def test_empty_gate(self): call('awk','-f',ROOT/'gate.awk',ok=False)
    def test_bad_model(self):
        call('awk','-v','model=/dev/null','-f',ROOT/'score.awk',data=feature(wave()),ok=False)

# These utilities replace only local device commands, inside a temporary folder.
# The shell, feature extraction, fitting, holdout gate, and inference run unchanged.
IW="""#!/bin/sh
case "$*" in
'dev') printf 'phy#0\\n Interface ap0\\n type AP\\nphy#1\\n Interface mon0\\n type monitor\\nphy#2\\n Interface laptop0\\n type managed\\n';;
'dev ap0 info') printf 'Interface ap0\\n addr 02:00:00:00:00:01\\n type AP\\n wiphy 0\\n channel 1 (2412 MHz), width: 20 MHz\\n';;
'dev mon0 info') printf 'Interface mon0\\n addr 02:00:00:00:00:02\\n type monitor\\n wiphy %s\\n channel 1 (%s MHz), width: 20 MHz\\n' "$PHY" "$FREQ";;
'dev laptop0 info') printf 'Interface laptop0\\n addr 02:00:00:00:00:03\\n type managed\\n wiphy 2\\n channel 1 (2412 MHz), width: 20 MHz\\n';;
'dev laptop0 link') echo 'Connected to 02:00:00:00:00:01 (on laptop0)';;
'dev laptop0 station get 02:00:00:00:00:01')
  cat /proc/uptime | awk '{print "rx packets: " int($1*50); print "signal: -53 dBm"}';;
*) exit 5;;
esac
"""
TCP="""#!/bin/sh
case "$*" in
*"type mgt subtype beacon and wlan addr2 02:00:00:00:00:01 and wlan addr3 02:00:00:00:00:01") ;;
*) exit 1;;
esac
n=$(cat "$STATE" 2>/dev/null || echo 0)
echo $((n+1)) >"$STATE"
block=$(((n-1)/6+1))
move=0
case "$block" in 2|4|5|7) move=1;; esac
if [ "$FLAT" = yes ]; then move=0;fi
awk -v move="$move" 'BEGIN{for(i=0;i<39;i++) printf "%.6f 100us tsft 2412 MHz %ddBm signal -95dBm noise Beacon (test)\\n",1723456000+i*.1024,-50+move*3*(i%5)}'
"""
class IntegrationTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup)
        self.d=Path(d.name)
        for p in ROOT.iterdir():
            if p.is_file() and p.suffix in ['.model','.awk',''] and not p.name.startswith('local-'): shutil.copy(p,self.d/p.name)
        bins=self.d/'bin';bins.mkdir()
        for name,src in {'iw':IW,'tcpdump':TCP,'sleep':'#!/bin/sh\nexit 0\n',
                         'ping':'#!/bin/sh\nexit 0\n','ip':'#!/bin/sh\necho default via 192.0.2.1 dev laptop0\n'}.items():
            path=bins/name;path.write_text(src);path.chmod(0o700)
        self.env=dict(os.environ,PATH=str(bins)+':'+os.environ['PATH'],PHY='1',FREQ='2412',FLAT='no',STATE=str(self.d/'state'))
    def sense(self, *args, ok=True):
        return call('sh',self.d/'sense',*args,ok=ok,env=self.env)
    def test_check(self):
        s=self.sense('check')
        self.assertIn('probe self ap0 mon0',s);self.assertNotIn('02:00:',s)
    def test_two_bands(self):
        self.env['FREQ']='5180'
        self.assertIn('Different channels',self.sense('probe','self','ap0','mon0',ok=False))
    def test_same_phy(self):
        self.env['PHY']='0'
        self.assertIn('One PHY',self.sense('probe','self','ap0','mon0',ok=False))
    def test_live_requires_cal(self):
        self.assertIn('No matching',self.sense('once','self','ap0','mon0',ok=False))
    def test_flat_rejected(self):
        self.env['FLAT']='yes'
        self.assertIn('INCONCLUSIVE',self.sense('calibrate','self','ap0','mon0',ok=False))
        self.assertEqual(list(self.d.glob('local-*.model')),[])
    def test_end_to_end(self):
        s=self.sense('calibrate','self','ap0','mon0')
        self.assertIn('quiet 12/12, walking 12/12',s)
        self.assertIn('QUIET_LIKE',self.sense('once','self','ap0','mon0'))
        (self.d/'state').write_text('8')
        self.assertIn('MOTION_LIKE',self.sense('once','self','ap0','mon0'))
    def test_ubuntu(self):
        (self.d/'bin'/'sleep').unlink()
        self.assertIn('Input available',self.sense('probe','ubuntu'))
    def test_reader(self):
        f=self.d/'reader'
        f.write_text('#!/bin/sh\necho 123 -55\n');f.chmod(0o700)
        self.assertIn('stale_reader',self.sense('probe','vendor',f,ok=False))
    def test_export(self):
        proc=subprocess.run(['sh',self.d/'sense','record','self','ap0','mon0'],env=self.env,text=True,capture_output=True,check=True)
        self.assertEqual(len(proc.stdout.splitlines()),390)
        out=score(proc.stdout)
        self.assertEqual(len(out.splitlines()),10)
        self.assertIn('QUIET_LIKE',out)
        self.assertIn('MOTION_LIKE',out)
    def test_replay(self):
        f=self.d/'test data.csv';f.write_text(wave())
        self.assertIn('MOTION_LIKE',self.sense('replay',f))
if __name__=='__main__': unittest.main(verbosity=2)
