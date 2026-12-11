"""Harness-only rerun baseline on the exact updated sets; no cache or oracle."""
import hashlib,json,subprocess,time
from pathlib import Path
from pupsi.experiment import free_port

def measure(root,histories,labels,config):
    root=Path(root);root.mkdir(parents=True,exist_ok=False)
    results=[]
    for day,label in enumerate(labels):
        if label['purpose']!='measured':continue
        case=root/f'u{label["u"]}'
        case.mkdir(exist_ok=True)
        sets=[];paths=[]
        for role,h in zip(('S','R'),histories):
            change=h['updates'][day]
            values=(set(h['initial'])-set(change['minus']))|set(change['plus'])
            sets.append(values);path=case/f'{role}.csv'
            content='\n'.join(sorted(values))+'\n'
            if path.exists():assert path.read_text()==content
            else:path.write_text(content)
            paths.append(path)
        folder=case/f'rep{label["rep"]}';folder.mkdir()
        port=free_port();processes={};logs={};start=time.perf_counter()
        try:
            for role,index in (('R',1),('S',0)):
                log=(folder/f'{role}.log').open('w');logs[role]=log
                cmd=[config['rr22_binary'],str(index),str(paths[index]),
                     str(folder/f'{role}.out'),str(folder/f'{role}.json'),f'127.0.0.1:{port}',
                     str(config['rr22_ssp']),str(config['rr22_threads'])]
                processes[role]=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
            for process in processes.values():assert process.wait(timeout=120)==0
        finally:
            for process in processes.values():
                if process.poll() is None:process.kill();process.wait()
            for log in logs.values():log.close()
        wall=time.perf_counter()-start
        s=json.loads((folder/'S.json').read_text());r=json.loads((folder/'R.json').read_text())
        assert not (folder/'S.out').exists() and 'intersection_size' not in s
        output=set((folder/'R.out').read_text().splitlines());assert output==sets[0]&sets[1]
        assert s['sent_bytes']==r['received_bytes'] and r['sent_bytes']==s['received_bytes']
        results.append({'u':label['u'],'rep':label['rep'],'protocol_seconds':max(s['core_seconds'],r['core_seconds']),
                        'wrapper_wall_seconds':wall,'MB':(s['sent_bytes']+r['sent_bytes'])/1e6,
                        'intersection_size':len(output),'folder':str(folder.relative_to(root)),
                        'input_sha256':{role:hashlib.sha256(path.read_bytes()).hexdigest() for role,path in zip(('S','R'),paths)}})
    (root/'summary.json').write_text(json.dumps(results,indent=2))
    return results
