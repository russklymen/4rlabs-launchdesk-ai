"""Manual, temporary loopback test. No provider connection."""
import os, sys, tempfile, socket, threading, time, json
from pathlib import Path
import httpx, uvicorn
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as folder, socket.socket() as sock:
    os.environ.update(DESK_DATA=folder, DESK_MODEL='')
    import app
    from session_helper import sign_in
    sock.bind(('127.0.0.1',0))
    server=uvicorn.Server(uvicorn.Config(app.app,log_level='error'))
    worker=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
    worker.start()
    try:
        for _ in range(100):
            if server.started:break
            time.sleep(.05)
        with httpx.Client(base_url='http://127.0.0.1:'+str(sock.getsockname()[1]),trust_env=False,headers={'X-Desk':'local'}) as client:
            sign_in(client)
            for q,expected in [('Check ORD-1001','Pro'),('When does it renew?','2027-01-15')]:
                with client.stream('POST','/api/stream',json={'q':q,'thread':'one'}) as res:
                    res.raise_for_status()
                    frames=[json.loads(line) for line in res.iter_lines()]
                    assert frames[-1]['type']=='done'
                    assert expected in ''.join(f.get('text','') for f in frames if f['type']=='delta')
            assert len(client.get('/api/state').json()['events'])==2
            print('Live localhost stream and follow-up passed.')
    finally:
        server.should_exit=True
        worker.join(5)
