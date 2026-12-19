import time,threading,webbrowser,urllib.request,uvicorn
def launch():
    for attempt in range(45):
        try:
            with urllib.request.urlopen('http://127.0.0.1:8022/',timeout=1) as r:
                if b'LaunchDesk' in r.read(2048):
                    webbrowser.open('http://127.0.0.1:8022/')
                    return
        except OSError:pass
        time.sleep(.4)
if __name__=='__main__':
    threading.Thread(target=launch,daemon=True).start()
    uvicorn.run('app:app',host='127.0.0.1',port=8022)
