import accounts,engine as e

def sign_in(client):
    accounts.setup()
    role=client.post('/account/register',json={'name':'tester','password':'demonstration-only','title':'Test property'})
    assert role.status_code==200,role.text
    key=client.get('/session').json()['spaces'][0]['id']
    client.headers['X-Workspace']=key
    marker=e.workspace.set(key)
    e.initialize()
    return marker
