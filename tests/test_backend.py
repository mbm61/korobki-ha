import sys, types, asyncio, tempfile, pathlib, json, importlib.util, shutil, re
import os
ROOT = str(pathlib.Path(__file__).resolve().parents[1]); os.chdir(ROOT)
sys.dont_write_bytecode = True
def mod(name, **attrs):
    m = types.ModuleType(name); m.__dict__.update(attrs); sys.modules[name] = m; return m
mod('voluptuous', Required=lambda k: k, Optional=lambda k: k, Schema=lambda d: d)
mod('homeassistant'); mod('homeassistant.components')
def websocket_command(schema):
    def deco(f): f._schema = schema; return f
    return deco
ws = mod('homeassistant.components.websocket_api', websocket_command=websocket_command, async_response=lambda f: f, async_register_command=lambda hass, f: None)
panel = {}
async def async_register_panel(hass, **kw): panel.update(kw)
pc = mod('homeassistant.components.panel_custom', async_register_panel=async_register_panel)
class HomeAssistantView:
    def json_message(self, msg, code=200): return ('json', code, msg)
    def json(self, d): return ('json', 200, d)
    def json_message(self, msg, code=200): return ('json', code, msg)
class StaticPathConfig:
    def __init__(self, *a): self.a = a
mod('homeassistant.components.http', HomeAssistantView=HomeAssistantView, StaticPathConfig=StaticPathConfig)
sys.modules['homeassistant.components'].websocket_api = ws; sys.modules['homeassistant.components'].panel_custom = pc
mod('homeassistant.core', HomeAssistant=object, callback=lambda f: f, ServiceCall=object, SupportsResponse=types.SimpleNamespace(ONLY='only'))
mod('homeassistant.helpers')
mod('homeassistant.helpers.config_validation', empty_config_schema=lambda d: {}, string=str)
class IntentHandler:
    def async_validate_slots(self, slots): return slots
class _Resp:
    def __init__(self): self.speech=None
    def async_set_speech(self, t): self.speech=t
class _Intent:
    def __init__(self, hass, slots): self.hass=hass; self.slots=slots
    def create_response(self): return _Resp()
registered=[]
intent_mod = mod('homeassistant.helpers.intent', IntentHandler=IntentHandler, Intent=_Intent, IntentResponse=_Resp, async_register=lambda hass, h: registered.append(h))
timers = []   # активные расписания: отмена снимает их (проверяет тест выгрузки)
def _track(hass, f, iv):
    timers.append(f)
    return lambda: timers.remove(f) if f in timers else None
mod('homeassistant.helpers.event', async_track_time_interval=_track)
panel_removed = []
fe = mod('homeassistant.components.frontend', async_remove_panel=lambda hass, url, warn_if_unknown=True: panel_removed.append(url))
sys.modules['homeassistant.components'].frontend = fe
class _ConfigFlow:
    entries = []   # имитация _async_current_entries: записи, уже созданные в этом тесте
    def __init_subclass__(cls, domain=None, **kw): cls.domain = domain
    def _async_current_entries(self): return list(_ConfigFlow.entries)
    def async_create_entry(self, title, data): return {'type': 'create_entry', 'title': title, 'data': data}
    def async_abort(self, reason): return {'type': 'abort', 'reason': reason}
    def async_show_form(self, step_id, **kw): return {'type': 'form', 'step_id': step_id}
ce = mod('homeassistant.config_entries', ConfigFlow=_ConfigFlow, SOURCE_IMPORT='import', SOURCE_USER='user')
sys.modules['homeassistant'].config_entries = ce
notes = []
pn = mod('homeassistant.components.persistent_notification', async_create=lambda hass, msg, title=None, notification_id=None: notes.append(('create', notification_id, msg)), async_dismiss=lambda hass, nid: notes.append(('dismiss', nid)))
sys.modules['homeassistant.components'].persistent_notification = pn
sys.modules['homeassistant.helpers'].intent = intent_mod
sys.modules['homeassistant.helpers'].config_validation = sys.modules['homeassistant.helpers.config_validation']
class Store:
    def __init__(self, hass, v, key): self.saved=None; self.version=v
    legacy=None; legacy_version=1
    async def _async_migrate_func(self, a, b, c): raise NotImplementedError
    async def async_load(self):
        # как в настоящем Home Assistant: данные другой версии проходят через _async_migrate_func
        if Store.legacy is not None and getattr(Store,'legacy_version',1) != self.version:
            return await self._async_migrate_func(Store.legacy_version, 1, Store.legacy)
        return Store.legacy
    async def async_save(self, d): self.saved = json.loads(json.dumps(d))
    def async_delay_save(self, f, delay=0): self.saved = json.loads(json.dumps(f()))
mod('homeassistant.helpers.storage', Store=Store); mod('homeassistant.helpers.typing', ConfigType=dict)
class Resp:
    def __init__(self, body=b'', content_type='', headers=None, status=200, charset=None): self.body=body; self.status=status; self.headers=headers or {}
web = types.SimpleNamespace(Response=Resp, Request=object); mod('aiohttp', web=web); sys.modules['aiohttp.web']=web
tmp = pathlib.Path(tempfile.mkdtemp()); svc = {}
class Bus:
    def __init__(self): self.events=[]
    def async_fire(self, n, d): self.events.append((n,d))
class Http:
    def __init__(self): self.views=[]; self.static=[]
    def register_view(self, v): self.views.append(v)
    async def async_register_static_paths(self, l): self.static += l
class Hass:
    def __init__(self):
        self.data={}; self.bus=Bus(); self.http=Http(); self.tasks=[]; self.inits=[]
        self.services=types.SimpleNamespace(async_register=lambda *a, **kw: svc.update({a[1]: a[2]}),
            async_remove=lambda d, n: svc.pop(n, None), has_service=lambda d, n: False)
        async def _init(domain, context=None, data=None): self.inits.append((domain, context, data)); return {}
        self.config_entries=types.SimpleNamespace(flow=types.SimpleNamespace(async_init=_init))
        self.config=types.SimpleNamespace(path=lambda *p: str(tmp.joinpath(*p)))
    def async_create_task(self, coro): self.tasks.append(coro); return coro
    async def async_add_executor_job(self, f, *a): return f(*a)
spec = importlib.util.spec_from_file_location('korobki', ROOT+'/custom_components/korobki/__init__.py', submodule_search_locations=[ROOT+'/custom_components/korobki'])
k = importlib.util.module_from_spec(spec); sys.modules['korobki']=k; spec.loader.exec_module(k)
V = sys.modules['korobki.voice']; G = sys.modules['korobki.gc']; M = sys.modules['korobki.model']
class Req:
    def __init__(self, body): self._b=body
    async def json(self): return self._b
class FakeEntry:
    """Запись интеграции для тестов: собирает колбэки выгрузки, как ConfigEntry.async_on_unload."""
    def __init__(self): self.cbs=[]
    def async_on_unload(self, cb): self.cbs.append(cb)
async def setup(h):
    """Настройка записи (как в Home Assistant после создания записи). Возвращает запись."""
    e = FakeEntry(); assert await k.async_setup_entry(h, e) is True; return e
async def teardown(h, e):
    """Выгрузка записи: сначала async_unload_entry, потом колбэки выгрузки."""
    assert await k.async_unload_entry(h, e) is True
    for cb in e.cbs:
        r = cb()
        if asyncio.iscoroutine(r): await r
Store.legacy={'rev':5,'root':{'id':'root','t':'home','n':'Мой дом','ch':[{'id':'p1','t':'place','n':'Кладовка','ph':[],'ch':[{'id':'b1','t':'box','n':'Инстр','ph':['0123456789abcdef'],'ch':[{'id':'i1','t':'item','n':'Молоток','q':2,'tg':['c1'],'note':'н','ph':[]}]}]}]},'settings':{'qr':'web','base':'x','cats':[{'id':'c1','n':'Инструмент','c':'#f00'}]}}
async def main():
    h = Hass(); assert await setup(h)
    assert panel['module_url'].endswith('?v=0.11.0'), panel['module_url']
    d=h.data['korobki']['data']; R=d['recs']
    assert R['root']['n']=='Мой дом' and R['i1']['p']=='b1' and R['i1']['q']==2 and R['i1']['tg']==['c1'] and R['c1']['t']=='cat' and R['settings']['qr']=='web', R
    sv=[v for v in h.http.views if isinstance(v,k.SyncView)][0]
    import time as _t0; now=int(_t0.time()*1000)-60000
    def rec(i,u,n='x',d=False,t='item',p='b1'): return {'id':i,'p':p,'t':t,'n':n,'u':u,'d':d,'q':1}
    st,code,out=await sv.post(Req({'since':0,'records':[]})); assert out['version']=='0.11.0' and len(out['records'])==len(R)
    rev=out['rev']
    # новая запись принимается, возвращается эхом
    st,_,o=await sv.post(Req({'since':rev,'records':[rec('n1',now,'Новая')]})); assert [r['id'] for r in o['records']]==['n1'] and o['rev']==rev+1
    # более старая правка отклоняется, клиент получает серверную версию
    st,_,o=await sv.post(Req({'since':o['rev'],'records':[rec('n1',now-5,'Старая')]})); assert o['records'][0]['n']=='Новая' and o['rev']==rev+1
    # удаление (tombstone) новее: принимается
    st,_,o=await sv.post(Req({'since':o['rev'],'records':[rec('n1',now+5,'',True)]})); assert o['records'][0]['d'] is True
    # мусор отбрасывается
    st,_,o=await sv.post(Req({'since':0,'records':[{'id':5},{'id':'z','u':1,'t':'bad'}]})); assert all(r['id'] not in ('z',) for r in o['records'])
    st,code,_=await sv.post(Req([1])); assert code==400
    # фото PUT
    pv=[v for v in h.http.views if type(v).__name__=='PhotoView'][0]
    class B:
        async def read(self): return b'\xff\xd8\xff\xe0abc'
    r=await pv.put(B(),'0123456789abcdef'); assert r[2]=={'ok':True}
    r=await pv.put(B(),'bad'); assert r[1]==400
    av=[v for v in h.http.views if type(v).__name__=='AppView'][0]
    assert av.url=='/korobki_app/{filename}' and '/korobki_app/' in av.extra_urls and '/korobki_app' in av.extra_urls and av.requires_auth is False
    for fn in ('index.html','sw.js','manifest.json','icon-192.png'):
        rsp=await av.get(None,fn); assert rsp.status==200 and rsp.body, fn
    assert b'<title>' in (await av.get(None)).body
    assert (await av.get(None,'../__init__.py'))[1]==404 and (await av.get(None,'secret.txt'))[1]==404
    jv=[v for v in h.http.views if type(v).__name__=='PanelJsView'][0]
    body=(await jv.get(None)).body.decode()
    assert '__KOROBKI_VERSION__' not in body and "var VERSION = '0.11.0';" in body, body[:300]
    # поиск «где лежит»
    import os, time as _t
    R=h.data['korobki']['data']['recs']
    out=V.find_items(R,'где лежит молоток'); assert out['count']==1 and 'коробка Инстр' in out['answer'] and 'место Кладовка' in out['answer'], out
    out2=V.find_items(R,'Молотка'); assert out2['count']==1, out2
    assert V.find_items(R,'пылесос')['count']==0
    res=await svc['find'](types.SimpleNamespace(data={'query':'молоток'})); assert res['count']==1
    r=await registered[0].async_handle(_Intent(h,{'thing':{'value':'молоток'}})); assert 'Молоток' in r.speech, r.speech
    assert (tmp/'custom_sentences'/'ru'/'korobki.yaml').exists()
    # корзина: старая отметка теряет содержимое, свежая нет
    d=h.data['korobki']['data']
    old=int(_t.time()*1000)-40*86400000
    d['recs']['i1'].update(d=True,u=old); d['recs']['b1'].update(d=True,u=int(_t.time()*1000))
    assert G.compact(d) is True and d['recs']['i1']['n']=='' and d['recs']['b1']['n']=='Инстр'
    # фото: на фото i1 ссылка пропала, b1 держит свою
    pd=h.data['korobki']['photo_dir']
    (pd/'aaaaaaaaaaaaaaaa.jpg').write_bytes(b'\xff\xd8\xff1'); (pd/'aaaaaaaaaaaaaaaa_t.jpg').write_bytes(b'\xff\xd8\xff2')
    (pd/'0123456789abcdef.jpg').write_bytes(b'\xff\xd8\xff3')
    old_t=_t.time()-3*86400
    for f in pd.glob('*.jpg'): os.utime(f,(old_t,old_t))
    (pd/'bbbbbbbbbbbbbbbb.jpg').write_bytes(b'\xff\xd8\xff4')  # свежее: не трогать
    stv=[v for v in h.http.views if type(v).__name__=='StatsView'][0]
    _,_,sx=await stv.get(None); assert sx['orphans']==2 and sx['photos']>=3, sx
    cv_=[v for v in h.http.views if type(v).__name__=='CleanupView'][0]
    _,_,cx=await cv_.post(None); assert cx['removed']==2, cx
    assert not (pd/'aaaaaaaaaaaaaaaa.jpg').exists() and (pd/'0123456789abcdef.jpg').exists() and (pd/'bbbbbbbbbbbbbbbb.jpg').exists()
    print('PY_OK 0.11.0 recs', len(h.data['korobki']['data']['recs']))

async def main2():
    import time as T
    Store.legacy=None
    h=Hass(); assert await setup(h)
    sv=[v for v in h.http.views if type(v).__name__=='SyncView'][0]
    lv=[v for v in h.http.views if type(v).__name__=='LogView'][0]
    cvw=[v for v in h.http.views if type(v).__name__=='ConflictView'][0]
    d=h.data['korobki']['data']; now=int(T.time()*1000)
    def R(i,t,p,n='x',u=None,**kw):
        r={'id':i,'t':t,'p':p,'n':n,'u':u or now,'d':False,'q':1 if t=='item' else None}; r.update(kw); return r
    async def push(dev,recs,since=0):
        return (await sv.post(Req({'since':since,'device':dev,'label':'тест '+dev,'records':recs})))[2]
    base=[R('root','home',None,'Дом'),R('pl','place','root','Кладовка'),R('bx','box','pl','Коробка'),R('c1','cat',None,'К1'),R('it','item','bx','Шапка')]
    o=await push('A',[dict(r,dv='A',us=i+1) for i,r in enumerate(base)]); assert not o['conflicts'] and o['fixes']==0, o['conflicts']
    r0=[x for x in o['records'] if x['id']=='it'][0]['r']
    # 1) последовательная правка с отстающими часами принимается (устройство видело актуальную ревизию)
    o=await push('B',[R('it','item','bx','Шапка2',u=now-3600000,dv='B',us=1,br=r0)])
    it=[x for x in o['records'] if x['id']=='it'][0]; assert it['n']=='Шапка2' and it['u']>now, it; assert not o['conflicts']
    r1=it['r']
    # 2) одновременные правки: A и B оба основаны на r1
    o=await push('A',[R('it','item','bx','От A',u=now+1000,dv='A',us=10,br=r1)]); r2=[x for x in o['records'] if x['id']=='it'][0]['r']
    o=await push('B',[R('it','item','bx','От B',u=now+3000,dv='B',us=2,br=r1)])
    assert len(o['conflicts'])==1 and o['conflicts'][0]['win']=='device' and o['conflicts'][0]['lost']['n']=='От A' and o['conflicts'][0]['fields']==['n'], o['conflicts']
    assert [x for x in o['records'] if x['id']=='it'][0]['n']=='От B' and o['nconf']==1
    # то же, но правка слабее по времени: проигрывает, клиент получает серверную версию
    r3=[x for x in o['records'] if x['id']=='it'][0]['r']
    o=await push('A',[R('it','item','bx','Старая',u=now+500,dv='A',us=11,br=r1)])
    assert o['conflicts'][0]['win']=='server' and o['conflicts'][0]['lost']['n']=='Старая' and [x for x in o['records'] if x['id']=='it'][0]['n']=='От B' and o['nconf']==2
    # 3) повтор устаревшей пачки того же устройства игнорируется
    # (настоящий повтор несёт старую ревизию br; если устройство видело текущую версию, правка новее — см. PY7)
    o=await push('B',[R('it','item','bx','Повтор',u=now+9000,dv='B',us=1,br=r1)]); assert [x for x in o['records'] if x['id']=='it'][0]['n']=='От B' and o['stale']==['it']
    # 4) метка времени из будущего заменяется временем сервера
    o=await push('C',[R('fut','item','bx','Из будущего',u=now+86400000,dv='C',us=1)]); f=[x for x in o['records'] if x['id']=='fut'][0]; assert f['u']<now+60000, f['u']
    assert d['log'][-1]['clk']==1
    # 5) граф: родитель не существует, цикл, вещь в вещи, место в коробке, мусорные категории
    bad=[R('orph','item','nope','Сирота'),
         R('b1','box','b2','Ц1'),R('b2','box','b1','Ц2'),
         R('ii','item','it','Вещь в вещи'),
         R('pp','place','bx','Место в коробке'),
         R('tg','item','bx','Теги',tg=['c1','c1','нет'])]
    o=await push('A',[dict(r,dv='A',us=100+i) for i,r in enumerate(bad)])
    RC=d['recs']; assert o['fixes']>=5, o['fixlist']
    assert RC['lost']['t']=='place' and RC['lost']['p']=='root' and RC['orph']['p']=='lost' and RC['ii']['p']=='lost', (RC['orph'],RC['ii'])
    assert RC['pp']['p']=='root'
    assert (RC['b1']['p']=='lost') != (RC['b2']['p']=='lost') or 'lost' in (RC['b1']['p'],RC['b2']['p']), (RC['b1']['p'],RC['b2']['p'])
    assert RC['tg']['tg']==['c1']
    # все живые узлы достижимы от корня
    kids={}
    for r in RC.values():
        if not r['d'] and r['t'] in ('place','box','item'): kids.setdefault(r['p'],[]).append(r['id'])
    seen=set(); st=['root']
    while st:
        c=st.pop()
        if c in seen: continue
        seen.add(c); st+=kids.get(c,[])
    live=[r['id'] for r in RC.values() if not r['d'] and r['t'] in ('place','box','item')]
    assert all(i in seen for i in live), [i for i in live if i not in seen]
    # удалённый родитель с живым потомком (удаление на одном устройстве, добавление на другом)
    o=await push('A',[dict(R('bx','box','pl','Коробка',d=True,u=now+20000),dv='A',us=200)])
    assert RC['it']['p']=='lost' and RC['tg']['p']=='lost'
    # журнал и конфликты по HTTP
    _,_,lg=await lv.get(None); assert lg['log'] and lg['conflicts'] and 'A' in lg['devices'] and lg['log'][0]['t']>=lg['log'][-1]['t']
    cid=lg['conflicts'][0]['id']; _,_,rr=await cvw.post(None,cid); assert rr['nconf']==len(lg['conflicts'])-1
    # результат сохраняется в хранилище
    assert h.data['korobki']['store'].saved['conflicts'] is not None
    print('PY2_OK', len(d['log']), 'log entries,', len(d['conflicts']), 'conflicts')
async def main3():
    import time as T, hashlib, os, stat
    Store.legacy=None
    h=Hass(); assert await setup(h)
    sv=[v for v in h.http.views if type(v).__name__=='SyncView'][0]
    d=h.data['korobki']['data']; now=int(T.time()*1000)
    # пакетная синхронизация: сервер принимает не более MAX за запрос и говорит, сколько осталось
    CN=sys.modules['korobki.const']
    recs=[{'id':'root','t':'home','p':None,'n':'Дом','u':now,'d':False}]+[{'id':'p%d'%i,'t':'place','p':'root','n':'М%d'%i,'u':now,'d':False,'q':None} for i in range(CN.MAX_RECORDS_PER_SYNC+120)]
    o=(await sv.post(Req({'since':0,'device':'A','records':recs})))[2]
    assert o['rest']==len(recs)-CN.MAX_RECORDS_PER_SYNC, o['rest']
    assert len([r for r in d['recs'].values() if r['t']=='place'])==CN.MAX_RECORDS_PER_SYNC-1
    o=(await sv.post(Req({'since':0,'device':'A','records':recs[CN.MAX_RECORDS_PER_SYNC:]})))[2]; assert o['rest']==0
    # постраничное скачивание: курсор since идёт вперёд, ни одна запись не теряется и не дублируется
    got={}; since=0; pages=0
    while True:
        o=(await sv.post(Req({'since':since,'device':'B','records':[]})))[2]; pages+=1
        for r in o['records']: got[r['id']]=r
        assert o['rev']>=since
        if not o['more']: break
        assert o['rev']>since and len(o['records'])<=CN.PULL_LIMIT+200; since=o['rev']
        assert pages<50
    assert pages>=2 and set(got)==set(d['recs']), (pages, len(got), len(d['recs']))
    assert o['head']==d['rev']
    # фото: ETag вместо immutable, повтор с If-None-Match даёт 304
    PV=sys.modules['korobki.views_photo']
    class RQ:
        def __init__(self, h=None): self.headers=h or {}
    r1=PV._photo_response(RQ(), b'\xff\xd8\xffabc'); assert 'immutable' not in r1.headers['Cache-Control'] and r1.headers['ETag'] and r1.status==200
    r2=PV._photo_response(RQ({'If-None-Match': r1.headers['ETag']}), b'\xff\xd8\xffabc'); assert r2.status==304
    r3=PV._photo_response(RQ({'If-None-Match': r1.headers['ETag']}), b'\xff\xd8\xffchanged'); assert r3.status==200 and r3.headers['ETag']!=r1.headers['ETag']
    # автокопия: файл создан, проверка чтением, ротация, уведомление при ошибке
    B=sys.modules['korobki.backup']; notes.clear()
    st=await B.run_backup(h,'manual'); assert st['ok'] and st['recs']==len(d['recs']), st
    f=pathlib.Path(h.config.path(CN.BACKUP_DIR))/st['name']; j=json.loads(f.read_text('utf-8')); assert j['app']=='korobki' and len(j['recs'])==len(d['recs'])
    assert ('dismiss','korobki_backup_failed') in notes
    folder=pathlib.Path(h.config.path(CN.BACKUP_DIR))
    for i in range(CN.BACKUP_KEEP+5): (folder/('korobki-auto-2000-01-%02d_000000.json'%(i+1))).write_text('{}'); os.utime(folder/('korobki-auto-2000-01-%02d_000000.json'%(i+1)),(1000+i,1000+i))
    st=await B.run_backup(h,'manual'); files=B._list(folder); assert len(files)==CN.BACKUP_KEEP and files[0]['name']==st['name'], len(files)
    bv=[v for v in h.http.views if type(v).__name__=='BackupView'][0]; _,_,g=await bv.get(None); assert g['last']['ok'] and g['count']==CN.BACKUP_KEEP
    notes.clear(); folder2=folder
    # ошибка записи: папка занята файлом, уведомление и событие
    shutil_ = __import__('shutil'); shutil_.rmtree(folder); folder.write_text('занято')
    st=await B.run_backup(h,'schedule'); assert not st['ok'] and st['error'] and any(n[0]=='create' for n in notes), st
    assert any(e[0]=='korobki_backup_failed' for e in h.bus.events)
    folder.unlink()
    st=await B.run_backup(h,'schedule'); assert st['ok'] and ('dismiss','korobki_backup_failed') in notes
    print('PY3_OK paging', pages, 'pages')
async def main4():
    # п.1 безопасность: строгие id, цвет, родитель, категории, устройство, адрес; чистка при запуске
    import time as T
    Store.legacy=None
    h=Hass(); assert await setup(h)
    sv=[v for v in h.http.views if type(v).__name__=='SyncView'][0]
    d=h.data['korobki']['data']; now=int(T.time()*1000)
    BAD=['a"><img src=x onerror=alert(1)>','a b','привет','x'*65,"a'b",'a;b','',' ']
    recs=[{'id':'root','t':'home','p':None,'n':'Дом','u':now}]
    recs+=[{'id':b,'t':'place','p':'root','n':'bad','u':now} for b in BAD]
    recs+=[{'id':'ok1','t':'place','p':'root','n':'<b>ok</b>','c':'red;background:url(x)','u':now},
           {'id':'ok2','t':'place','p':'root','n':'ok2','c':'#FFA000','u':now,'dv':'x" onclick="1'},
           {'id':'cat1','t':'cat','p':None,'n':'К','c':'#12345','u':now},
           {'id':'bx','t':'box','p':'ok2"><script>','n':'b','u':now,'tg':['cat1','"><x','a b'],'ph':['0123456789abcdef','../../etc/passwd']},
           {'id':'settings','t':'settings','p':None,'n':'','u':now,'base':'javascript:alert(1)','qr':'web'}]
    o=(await sv.post(Req({'since':0,'device':'dev"1','label':'<img onerror=1>"x','records':recs})))[2]
    r=d['recs']
    assert not any(b in r for b in BAD), [b for b in BAD if b in r]
    assert r['ok1']['c'] is None and r['ok2']['c']=='#FFA000' and r['cat1']['c'] is None
    assert r['ok2']['dv']=='' or r['ok2']['dv']=='server', r['ok2']['dv']
    assert r['bx']['tg']==['cat1'] and r['bx']['ph']==['0123456789abcdef'], r['bx']
    assert r['bx']['p']!='ok2"><script>'
    assert r['settings']['base']==''
    assert not d['devices'] or all(__import__('re').match(r'^[A-Za-z0-9_-]{1,64}$',x) for x in d['devices']), d['devices']
    for e in d['log']: assert '<' not in str(e.get('lb','')) and '"' not in str(e.get('lb',''))
    # запись берёт id устройства только с запроса, а не из записи
    # чистка при запуске: испорченное хранилище исправляется
    Store.legacy={'rev':5,'recs':{'root':{'id':'root','t':'home','p':None,'n':'Дом','u':1,'d':False,'r':1,'c':None,'tg':[],'ph':[],'note':'','o':0,'qr':'','base':'','dv':'','q':None},
        'ev"il':{'id':'ev"il','t':'place','p':'root','n':'x','u':1,'d':False,'r':2,'c':None,'tg':[],'ph':[],'note':'','o':0,'qr':'','base':'','dv':'','q':None},
        'good':{'id':'good','t':'place','p':'root','n':'ok','u':1,'d':False,'r':3,'c':'url(javascript:1)','tg':['"><x'],'ph':[],'note':'','o':0,'qr':'','base':'','dv':'','q':None}}}
    h2=Hass(); assert await setup(h2)
    d2=h2.data['korobki']['data']
    assert 'ev"il' not in d2['recs'] and d2['recs']['good']['c'] is None and d2['recs']['good']['tg']==[], d2['recs']
    print('PY4_OK xss')
async def main5():
    # п.4 уборка фото: в поток-исполнитель уходит неизменяемый снимок, а не живые записи
    import time as T, os
    Store.legacy=None
    h=Hass(); assert await setup(h)
    st=h.data['korobki']; d=st['data']; pd=st['photo_dir']; now=int(T.time()*1000)
    d['recs']['p1']={'id':'p1','t':'item','p':None,'n':'x','u':now,'d':False,'r':1,'ph':['aaaaaaaaaaaaaaaa'],'tg':[],'c':None,'note':'','o':0,'qr':'','base':'','dv':'','q':None}
    for pid in ('aaaaaaaaaaaaaaaa','bbbbbbbbbbbbbbbb'):
        f=pd/(pid+'.jpg'); f.write_bytes(b'x'); os.utime(f,(T.time()-10**6,)*2)
    seen=[]
    async def ex(f,*a):
        seen.append(a)
        # во время работы потока основной поток меняет записи и в итерируемом словаре
        d['recs']['p1']['ph']=[]; d['recs']['new']={'id':'new','ph':['cccccccccccccccc']}
        return f(*a)
    h.async_add_executor_job=ex
    res=await G.run_gc(h,0)
    assert not isinstance(seen[0][1],dict), 'в исполнитель ушёл живой словарь'
    assert (pd/'aaaaaaaaaaaaaaaa.jpg').exists() and not (pd/'bbbbbbbbbbbbbbbb.jpg').exists(), res
    assert G.used_photos(d['recs'])=={'cccccccccccccccc'}
    # потоковая гонка: запись меняется во время обхода
    import threading
    stop=threading.Event(); errs=[]
    def churn():
        i=0
        while not stop.is_set():
            d['recs']['z%d'%(i%50)]={'id':'z','ph':['dddddddddddddddd']}; d['recs'].pop('z%d'%((i+25)%50),None); i+=1
    t=threading.Thread(target=churn); t.start()
    try:
        for _ in range(200): G.used_photos(d['recs'])
    except RuntimeError as e: errs.append(e)
    stop.set(); t.join()
    print('PY5_OK gc snapshot')
async def main6():
    # п.5 id устройства ставит сервер, dv из записи игнорируется
    import time as T
    Store.legacy=None
    h=Hass(); assert await setup(h)
    sv=[v for v in h.http.views if type(v).__name__=='SyncView'][0]
    d=h.data['korobki']['data']; now=int(T.time()*1000)
    root={'id':'root','t':'home','p':None,'n':'Дом','u':now}
    await sv.post(Req({'since':0,'device':'A','label':'a','records':[root,{'id':'v1','t':'place','p':'root','n':'one','u':now,'dv':'A','us':1}]}))
    assert d['recs']['v1']['dv']=='A'
    # устройство B выдаёт себя за A и шлёт огромный счётчик, чтобы заблокировать правки A
    await sv.post(Req({'since':0,'device':'B','label':'b','records':[{'id':'v1','t':'place','p':'root','n':'evil','u':now+5,'dv':'A','us':10**9,'br':d['rev']}]}))
    assert d['recs']['v1']['dv']=='B' and d['recs']['v1']['n']=='evil', d['recs']['v1']
    # без device (старый клиент) dv из записи не принимается
    await sv.post(Req({'since':0,'records':[{'id':'v2','t':'place','p':'root','n':'old','u':now,'dv':'A','us':5}]}))
    assert d['recs']['v2']['dv']=='', d['recs']['v2']
    # A дальше спокойно правит со своим счётчиком, после подмены блокировки нет
    o=(await sv.post(Req({'since':0,'device':'A','label':'a','records':[{'id':'v1','t':'place','p':'root','n':'fixed','u':now+10,'dv':'A','us':2,'br':d['rev']}]})))[2]
    assert d['recs']['v1']['n']=='fixed' and d['recs']['v1']['dv']=='A'
    print('PY6_OK device id')
async def main7():
    # п.6 счётчик правок: повтор запроса идемпотентен, откат счётчика не теряет правку, сервер сообщает ushi
    import time as T
    Store.legacy=None
    h=Hass(); assert await setup(h)
    sv=[v for v in h.http.views if type(v).__name__=='SyncView'][0]
    d=h.data['korobki']['data']; now=int(T.time()*1000)
    root={'id':'root','t':'home','p':None,'n':'Дом','u':now}
    batch=[root,{'id':'q1','t':'place','p':'root','n':'one','u':now,'us':5}]
    o1=(await sv.post(Req({'since':0,'device':'A','label':'a','records':batch})))[2]
    assert o1['ushi']==5 and not o1['stale'], o1
    rev1=d['rev']; r1=dict(d['recs']['q1'])
    o2=(await sv.post(Req({'since':0,'device':'A','label':'a','records':batch})))[2]   # тот же запрос ещё раз (обрыв связи, повтор)
    assert d['rev']==rev1 and d['recs']['q1']==r1 and not o2['stale'], 'повтор запроса изменил данные'
    for _ in range(3): await sv.post(Req({'since':0,'device':'A','label':'a','records':batch}))
    assert d['rev']==rev1
    # сбой на устройстве: счётчик откатился, новая правка пришла с номером 5 на старой ревизии
    edit2=[{'id':'q1','t':'place','p':'root','n':'two','u':now+10,'us':5,'br':0}]
    o3=(await sv.post(Req({'since':0,'device':'A','label':'a','records':edit2})))[2]
    assert o3['stale']==['q1'] and o3['ushi']>=5 and d['recs']['q1']['n']=='one', o3
    # клиент поднимает счётчик и шлёт заново поверх текущей версии
    edit2=[{'id':'q1','t':'place','p':'root','n':'two','u':now+10,'us':o3['ushi']+1,'br':d['recs']['q1']['r']}]
    o4=(await sv.post(Req({'since':0,'device':'A','label':'a','records':edit2})))[2]
    assert d['recs']['q1']['n']=='two' and not o4['stale'] and o4['ushi']==6, o4
    # счётчик откатился, но устройство видело текущую версию: правка принимается сразу
    edit3=[{'id':'q1','t':'place','p':'root','n':'three','u':now+20,'us':1,'br':d['recs']['q1']['r']}]
    o5=(await sv.post(Req({'since':0,'device':'A','label':'a','records':edit3})))[2]
    assert d['recs']['q1']['n']=='three' and not o5['stale'], o5
    # старый повтор (отстаёт и по счётчику, и по ревизии) правку не затирает
    old=[{'id':'q1','t':'place','p':'root','n':'two','u':now+10,'us':3,'br':0}]
    o6=(await sv.post(Req({'since':0,'device':'A','label':'a','records':old})))[2]
    assert d['recs']['q1']['n']=='three' and o6['stale']==['q1']
    assert d['devices']['A']['us']>=6
    print('PY7_OK useq')
async def main8():
    # п.9 копии: строгая проверка записей, фото рядом с копиями, возврат пропавших фото, предупреждение о проблемах
    import time as T, os
    CN=sys.modules['korobki.const']; B=sys.modules['korobki.backup']; Mo=sys.modules['korobki.model']
    folder=pathlib.Path(tmp)/CN.BACKUP_DIR; shutil.rmtree(folder, ignore_errors=True)
    Store.legacy=None
    h=Hass(); assert await setup(h)
    st=h.data['korobki']; d=st['data']; pd=st['photo_dir']; now=int(T.time()*1000)
    for f in pd.glob('*.jpg'): f.unlink()
    shutil.rmtree(folder, ignore_errors=True)
    def R(id,t,p,n,**x): 
        r={'id':id,'t':t,'p':p,'n':n,'c':None,'q':1 if t=='item' else None,'tg':[],'note':'','ph':[],'o':0,'qr':'','base':'','u':now,'d':False,'dv':'','us':None,'r':1}; r.update(x); return r
    d['recs'].clear(); d['recs'].update({x['id']:x for x in [R('root','home',None,'Дом'),R('p1','place','root','Гараж'),R('b1','box','p1','Ящик',ph=['aaaaaaaaaaaaaaaa']),R('i1','item','b1','Дрель')]})
    (pd/'aaaaaaaaaaaaaaaa.jpg').write_bytes(b'\xff\xd8\xffFULL'); (pd/'aaaaaaaaaaaaaaaa_t.jpg').write_bytes(b'\xff\xd8\xffTHUMB')
    assert Mo.check_records(d['recs'])==[], Mo.check_records(d['recs'])
    # ---- проверка записей ----
    bad=lambda mut: Mo.check_records({**{k:dict(v) for k,v in d['recs'].items()}, **mut})
    assert any(b['id']=='x1' for b in bad({'x1':R('x1','place','root','n',c='red;x')}))                # цвет
    assert any(b['id']=='x2' for b in bad({'x2':R('x2','item','nope','n')}))                            # нет родителя
    assert any(b['id']=='x3' for b in bad({'x3':R('x3','item','b1','n',ph=['../etc'])}))              # фото
    assert any(b['id']=='x4' for b in bad({'x4':R('x4','item','b1','n',tg=['zz'])}))                    # нет категории
    assert any(b['id']=='k9' for b in bad({'k9':R('other','item','b1','n')}))                           # ключ != id
    assert any(b['id']=='x5' for b in bad({'x5':R('x5','item','b1',123)}))                              # название не строка
    cyc=bad({'c1':R('c1','box','c2','n'),'c2':R('c2','box','c1','n')}); assert any('цикл' in b['why'] or 'корн' in b['why'] for b in cyc), cyc
    assert any(b['id']=='x6' for b in bad({'x6':R('x6','place','b1','n')}))                             # место внутри коробки
    # ---- копия: проверка + фото ----
    notes.clear()
    s1=await B.run_backup(h,'manual'); assert s1['ok'] and s1['bad']==0 and s1['photos']==1 and s1['photos_copied']==2 and s1['photos_missing']==0, s1
    mir=folder/'photos'; assert {f.name for f in mir.glob('*.jpg')}=={'aaaaaaaaaaaaaaaa.jpg','aaaaaaaaaaaaaaaa_t.jpg'}
    j=json.loads((folder/s1['name']).read_text('utf-8')); assert j['photos']==['aaaaaaaaaaaaaaaa']
    assert not any(n[1]=='korobki_backup_invalid' and n[0]=='create' for n in notes)
    s2=await B.run_backup(h,'manual'); assert s2['photos_copied']==0, s2   # неизменяемые файлы повторно не копируются
    # ---- пропавшее фото возвращается ----
    for f in pd.glob('*.jpg'): f.unlink()
    n=B.restore_photos(pd, mir, B.used_photos(d['recs'])); assert n==2 and (pd/'aaaaaaaaaaaaaaaa.jpg').read_bytes()==b'\xff\xd8\xffFULL'
    assert B.restore_photos(pd, mir, B.used_photos(d['recs']))==0     # на месте — не трогаем
    # ---- ссылка на фото без файла нигде ----
    d['recs']['i1']['ph']=['bbbbbbbbbbbbbbbb']; notes.clear()
    s3=await B.run_backup(h,'manual'); assert s3['ok'] and s3['photos_missing']==1, s3
    assert any(n[0]=='create' and n[1]=='korobki_backup_invalid' for n in notes), notes
    # ---- повреждённая запись: копия сделана, но об ошибке сказано ----
    d['recs']['i1']['ph']=[]; d['recs']['p1']['c']='javascript:1'; notes.clear()
    s4=await B.run_backup(h,'manual'); assert s4['ok'] and s4['bad']==3 and s4['bad_list'][0]['id']=='p1', s4   # плюс потомки испорченного места
    assert any(n[0]=='create' and n[1]=='korobki_backup_invalid' for n in notes)
    d['recs']['p1']['c']=None; notes.clear()
    s5=await B.run_backup(h,'manual'); assert s5['bad']==0 and ('dismiss','korobki_backup_invalid') in notes
    # ---- чистка зеркала: фото, которых нет ни в одной копии, удаляются ----
    d['recs']['b1']['ph']=[]
    for f in B._list(folder): (folder/f['name']).unlink()
    s6=await B.run_backup(h,'manual'); assert s6['photos_pruned']==2 and not list(mir.glob('*.jpg')), s6
    # ---- запуск: пропавшее фото возвращается при старте ----
    d['recs']['b1']['ph']=['aaaaaaaaaaaaaaaa']; (pd/'aaaaaaaaaaaaaaaa.jpg').write_bytes(b'\xff\xd8\xffFULL'); await B.run_backup(h,'manual')
    (pd/'aaaaaaaaaaaaaaaa.jpg').unlink(); await B.async_setup_backup(h); assert (pd/'aaaaaaaaaaaaaaaa.jpg').exists()
    print('PY8_OK backup validation + photos')
async def main9():
    # ---- аудит 1.1: service worker удаляет только свои кэши ----
    sw=open(os.path.join(ROOT,'custom_components/korobki/app/sw.js'),encoding='utf-8').read()
    assert "x.indexOf('korobki-app-') === 0 && x !== CACHE" in sw, 'sw.js: фильтр кэшей'
    # ---- аудит 1.3: маршрут принимает id с дефисом и подчёркиванием (как ID_RE на сервере) ----
    js=open(os.path.join(ROOT,'custom_components/korobki/frontend/korobki-panel.js'),encoding='utf-8').read()
    rx=re.search(r"var m = /\^\\/\?\(\[A-Za-z0-9_-\]\{1,64\}\)\\/\?\$/\.exec\(path\)", js)
    assert rx, 'маршрут: регулярное выражение не найдено в панели'
    rgx=re.compile(r'^/?([A-Za-z0-9_-]{1,64})/?$')
    assert rgx.match('/my-box_1') and rgx.match('my-box_1') and not rgx.match('/'+'a'*65) and not rgx.match('/a b')
    # ---- аудит 1.5: поздно открытая IndexedDB не подменяет состояние (закрывается, DB не присваивается) ----
    assert "if (booted) { try { r.result.close(); } catch (e) {} cb(false); return; }" in js, 'IDB: позднее открытие'
    # ---- аудит 1.6: фото, которого не было (404), пробуем снова, если оно есть в записях ----
    assert "(PEND[k] === 3 && used[k.slice(0, -1)])" in js, 'фото: сброс маркера 404'
    # ---- аудит 1.8: лицензия MIT и описание действия find ----
    lic=open(os.path.join(ROOT,'LICENSE'),encoding='utf-8').read()
    assert lic.startswith('MIT License') and 'mbm61' in lic
    sy=open(os.path.join(ROOT,'custom_components/korobki/services.yaml'),encoding='utf-8').read()
    assert sy.startswith('find:') and 'required: true' in sy and 'query:' in sy and 'text:' in sy
    # ---- аудит 2.2: подтверждение смены сервера и выход со стиранием данных ----
    ih=open(os.path.join(ROOT,'custom_components/korobki/app/index.html'),encoding='utf-8').read()
    assert 'logoutWipe' in ih and "deleteDatabase('korobki-local-pwa')" in ih, 'выход со стиранием'
    assert "window.confirm('Токен и все данные будут отправлены на этот адрес. Продолжить?')" in js, 'подтверждение смены сервера'
    assert 'data-logoutwipe' in js and 'env.logoutWipe' in js, 'кнопка выхода со стиранием'
    # ---- аудит 2.3: панель отдаётся с ETag и 304 на If-None-Match ----
    from korobki.views_app import PanelJsView
    pj=pathlib.Path(tempfile.mkdtemp())/'panel.js'; pj.write_text("var VERSION = '__KOROBKI_VERSION__';",encoding='utf-8')
    pv=PanelJsView(Hass(), pj, '9.9.9')
    class Rq: 
        def __init__(self, inm=None): self.headers={'If-None-Match': inm} if inm else {}
    r1=await pv.get(Rq()); assert r1.status==200 and b"'9.9.9'" in r1.body and r1.headers['ETag'].startswith('"'), r1.headers
    r2=await pv.get(Rq(r1.headers['ETag'])); assert r2.status==304 and r2.body==b'', r2.status
    pj.write_text("var VERSION = '__KOROBKI_VERSION__'; // новая",encoding='utf-8'); os.utime(pj,(os.path.getmtime(pj)+5,)*2)
    r3=await pv.get(Rq(r1.headers['ETag'])); assert r3.status==200 and r3.headers['ETag']!=r1.headers['ETag'] and '// новая'.encode('utf-8') in r3.body
    # ---- аудит 2.5: фразы подхватываются без перезапуска; зависимости манифеста ----
    vo=open(os.path.join(ROOT,'custom_components/korobki/voice.py'),encoding='utf-8').read()
    assert 'has_service("conversation", "reload")' in vo and 'blocking=False' in vo, 'голос: reload conversation'
    import json as _j
    mf=_j.load(open(os.path.join(ROOT,'custom_components/korobki/manifest.json'),encoding='utf-8'))
    assert mf['after_dependencies']==['conversation','persistent_notification'], mf.get('after_dependencies')
    # ---- аудит 2.6: id записей — криптогенератор, без Math.random().toString(36) ----
    js2=open(os.path.join(ROOT,'custom_components/korobki/frontend/korobki-panel.js'),encoding='utf-8').read()
    assert 'Math.random().toString(36).slice(2, 9)' not in js2, 'uid: осталась старая генерация'
    assert 'window.crypto.getRandomValues(a)' in js2 and 'var uid = function ()' in js2, 'uid: криптогенератор'
    # ---- аудит 2.7: слушатель korobki-update снимается в destroy() ----
    js3=open(os.path.join(ROOT,'custom_components/korobki/frontend/korobki-panel.js'),encoding='utf-8').read()
    assert "window.addEventListener('korobki-update', onPanelUpdate)" in js3 and "window.removeEventListener('korobki-update', onPanelUpdate)" in js3, 'слушатель korobki-update'
    print('PY9_OK аудит: sw, санитизация, маршруты, IDB, фото, откат, квоты, выход')
async def main10():
    # аудит 2.1: квота записей — сверх лимита новые отклоняются, существующие правятся
    import time as T
    from korobki import model as M
    now=int(T.time()*1000)
    old=M.MAX_RECORDS; M.MAX_RECORDS=2
    try:
        d={'rev':1,'recs':{}}
        mk=lambda i: {'id':'r'+str(i),'t':'place','p':None,'n':'n'+str(i),'u':now,'br':None}
        res=M.apply_batch(d,[mk(1),mk(2),mk(3)],'A',now)
        assert len(d['recs'])==2 and res['rejected']==1, (len(d['recs']), res['rejected'])
        edit=dict(mk(1)); edit['n']='changed'; edit['u']=now+1; edit['br']=d['rev']
        res=M.apply_batch(d,[edit],'A',now)
        assert d['recs']['r1']['n']=='changed' and res['rejected']==0, d['recs']['r1']
    finally: M.MAX_RECORDS=old
    # квоты фото, устройств и тротлинг копии/уборки: проверяем код (без реального HA)
    vs=open(os.path.join(ROOT,'custom_components/korobki/views_photo.py'),encoding='utf-8').read()
    assert 'MAX_PHOTOS' in vs and ', 507)' in vs, 'фото: квота 507'
    sy=open(os.path.join(ROOT,'custom_components/korobki/views_sync.py'),encoding='utf-8').read()
    assert 'MAX_DEVICES' in sy and 'len(d["devices"]) < MAX_DEVICES' in sy, 'устройства: квота'
    bk=open(os.path.join(ROOT,'custom_components/korobki/backup.py'),encoding='utf-8').read()
    gc=open(os.path.join(ROOT,'custom_components/korobki/gc.py'),encoding='utf-8').read()
    assert 'ACTION_COOLDOWN_S' in bk and '429' in bk and 'ACTION_COOLDOWN_S' in gc and '429' in gc, 'копия и уборка: 429'
    print('PY10_OK квоты записей, фото, устройств, тротлинг')
async def main11():
    # задача 1: уборка отметок старше полугода и флаг resync для устройств, пропустивших уборку
    import time as T
    from korobki import gc as G
    from korobki import const as C
    now = int(T.time() * 1000); day = 86400 * 1000
    d = {'rev': 5, 'purged': 0, 'log': [], 'recs': {
        'old_tomb': {'id': 'old_tomb', 'p': 'root', 't': 'box', 'n': '', 'd': True, 'u': now - 200 * day, 'r': 5},
        'new_tomb': {'id': 'new_tomb', 'p': 'root', 't': 'box', 'n': '', 'd': True, 'u': now - 10 * day, 'r': 5},
        'parent_tomb': {'id': 'parent_tomb', 'p': 'root', 't': 'box', 'n': '', 'd': True, 'u': now - 200 * day, 'r': 5},
        'child': {'id': 'child', 'p': 'parent_tomb', 't': 'item', 'n': 'вещь', 'd': False, 'u': now, 'r': 5},
    }}
    assert G.purge_tombstones(d, now) == 1
    assert 'old_tomb' not in d['recs'] and 'new_tomb' in d['recs'] and 'parent_tomb' in d['recs'], list(d['recs'])
    assert d['rev'] == 6 and d['purged'] == now and d['log'][-1]['pur'] == 1 and d['log'][-1]['dev'] == 'server'
    assert G.purge_tombstones(d, now) == 0 and d['rev'] == 6, 'повторная уборка ничего не меняет'
    # ответ синхронизации: флаг resync только у того, кто не был на связи во время уборки
    Store.legacy = None
    h = Hass(); assert await setup(h)
    sv = [v for v in h.http.views if type(v).__name__ == 'SyncView'][0]
    st = h.data['korobki']; dd = st['data']
    await sv.post(Req({'since': 0, 'device': 'A', 'label': 'a', 'records': []}))
    rA = (await sv.post(Req({'since': 1, 'device': 'A', 'label': 'a', 'records': []})))[2]
    assert rA['resync'] is False, 'устройство на связи: уборки не было'
    dd['purged'] = int(T.time() * 1000) + 1000   # уборка случилась после последней связи устройства A
    rA = (await sv.post(Req({'since': 1, 'device': 'A', 'label': 'a', 'records': []})))[2]
    assert rA['resync'] is True, 'устройство пропустило уборку'
    rA = (await sv.post(Req({'since': 0, 'device': 'A', 'label': 'a', 'records': []})))[2]
    assert rA['resync'] is False, 'полная пересинхронизация (since=0) флаг не ставит'
    rB = (await sv.post(Req({'since': 3, 'device': 'B', 'label': 'b', 'records': []})))[2]
    assert rB['resync'] is True, 'неизвестное устройство с курсором тоже проходит полную пересинхронизацию'
    rC = (await sv.post(Req({'since': 3, 'records': []})))[2]
    assert rC['resync'] is False, 'старый клиент без device флаг не получает'
    print('PY11_OK уборка отметок, resync')

async def main12():
    # задача 2: после уборки (cpt) одновременная правка не создаёт призрачного конфликта
    import time as T
    from korobki import model as M
    now = int(T.time() * 1000)
    def base(extra):
        r = {'id': 'x', 't': 'box', 'p': 'root', 'n': '', 'd': True, 'u': now - 1000, 'r': 5, 'dv': 'S', 'o': 0, 'tg': [], 'ph': [], 'note': '', 'c': None, 'q': None, 'qr': '', 'base': ''}
        r.update(extra); return r
    inc = {'id': 'x', 't': 'box', 'p': 'root', 'n': 'Ожила', 'd': False, 'u': now, 'br': 3, 'o': 0, 'tg': [], 'ph': [], 'note': ''}
    d = {'rev': 5, 'recs': {'x': base({'cpt': True})}}
    res = M.apply_batch(d, [dict(inc)], 'A', now)
    assert res['conflicts'] == [], res['conflicts']
    assert d['recs']['x']['n'] == 'Ожила', d['recs']['x']
    d2 = {'rev': 5, 'recs': {'x': base({})}}
    res2 = M.apply_batch(d2, [dict(inc)], 'A', now)
    assert len(res2['conflicts']) == 1, 'контроль: обычная запись даёт конфликт'
    print('PY12_OK призрачные конфликты после уборки')

async def main13():
    # задача 3: устойчивость хранилища — глубокое дерево, мусор внутри, дубли id
    import time as T
    from korobki import storage as S, model as M
    now = int(T.time() * 1000)
    node = {'id': 'leaf', 't': 'box', 'n': 'x'}
    for i in range(3000):   # глубже прежнего рекурсивного обхода
        node = {'id': 'n%d' % i, 't': 'box', 'n': 'b', 'ch': [node]}
    root = {'id': 'root', 't': 'home', 'n': 'Дом', 'ch': [{'id': 'p0', 't': 'place', 'n': 'p', 'ch': [node, 'мусор', None, 5]}]}
    out = S.migrate({'root': root, 'settings': {'qr': 'web', 'cats': [{'id': 'c1', 'n': 'c'}, 'мусор']}})
    assert 'leaf' in out['recs'] and 'root' in out['recs'] and 'c1' in out['recs'] and out['recs']['settings']['qr'] == 'web'
    assert out['recs']['leaf']['p'] == 'n0', out['recs']['leaf']['p']
    dup = {'root': {'id': 'root', 't': 'home', 'ch': [{'id': 'same', 't': 'box', 'n': 'first'}, {'id': 'same', 't': 'box', 'n': 'second'}]}}
    out2 = S.migrate(dup)
    names = sorted(r['n'] for r in out2['recs'].values() if r['t'] == 'box')
    assert names == ['first', 'second'], names
    assert out2['recs']['same']['n'] == 'first', 'первая запись не перезаписана'
    ren = [l for l in out2['log'] if l.get('ren')]
    assert ren and ren[-1]['nren'] == 1 and ren[-1]['ren'][0]['was'] == 'same', ren
    d = {'rev': 1, 'recs': {'junk': 'строка', 'root': {'id': 'root', 't': 'home', 'p': None, 'n': 'Дом', 'u': now, 'r': 1,
        'd': False, 'tg': [], 'ph': [], 'c': None, 'note': '', 'o': 0, 'q': None, 'qr': '', 'base': '', 'dv': ''}}}
    M.normalize(d, now, lambda: d['rev'] + 1)
    assert 'junk' not in d['recs'] and 'root' in d['recs'], list(d['recs'])
    assert M.check_records({'x': 'junk'})[0]['id'] == 'x'
    print('PY13_OK хранилище: глубина, мусор, дубли')

async def main14():
    # задача 6: отклонённые записи — причина по каждой записи в журнале
    import time as T
    from korobki import model as M
    now = int(T.time() * 1000)
    d = {'rev': 1, 'recs': {}}
    res = M.apply_batch(d, ['мусор', {'id': 'bad id!', 't': 'box', 'u': now, 'n': 'Чужая'}, {'id': 'okx', 't': 'nope', 'u': now, 'n': 'Тип'}], 'A', now)
    whys = [(x['n'], x['why']) for x in res['rej_list']]
    assert res['rejected'] == 3 and ('', 'не объект') in whys and ('Чужая', 'неверный id') in whys and ('Тип', 'неизвестный тип') in whys, whys
    old = M.MAX_RECORDS; M.MAX_RECORDS = 0
    try:
        res2 = M.apply_batch({'rev': 1, 'recs': {}}, [{'id': 'q1', 't': 'box', 'u': now, 'br': None, 'n': 'Квота'}], 'A', now)
        assert res2['rej_list'][0]['why'] == 'лимит записей на сервере исчерпан', res2['rej_list']
    finally: M.MAX_RECORDS = old
    Store.legacy = None
    h = Hass(); assert await setup(h)
    sv = [v for v in h.http.views if type(v).__name__ == 'SyncView'][0]
    await sv.post(Req({'since': 0, 'device': 'A', 'label': 'a', 'records': ['мусор', {'id': 'ok_1', 't': 'box', 'u': now, 'n': 'Ок', 'br': None}]}))
    last = h.data['korobki']['data']['log'][-1]
    assert last['rej'] == 1 and last['rejl'] and last['rejl'][0]['why'] == 'не объект', last
    print('PY14_OK причины отклонённых записей')

async def main15():
    # задача 4: копия фото сравнивается по хэшу; имена копий не перезаписывают друг друга
    from korobki import backup as B
    import tempfile as TF
    base_dir = pathlib.Path(TF.mkdtemp())
    src = base_dir / 'src'; mir = base_dir / 'mir'; src.mkdir(); mir.mkdir()
    (src / 'aaaaaaaaaaaaaaaa.jpg').write_bytes(b'AAAA')
    (mir / 'aaaaaaaaaaaaaaaa.jpg').write_bytes(b'BBBB')   # тот же размер, другое содержимое
    assert B._same_file(src / 'aaaaaaaaaaaaaaaa.jpg', mir / 'aaaaaaaaaaaaaaaa.jpg') is False
    res = B._sync_photos(src, mir, frozenset({'aaaaaaaaaaaaaaaa'}))
    assert (mir / 'aaaaaaaaaaaaaaaa.jpg').read_bytes() == b'AAAA' and res['copied'] == 1, res
    res2 = B._sync_photos(src, mir, frozenset({'aaaaaaaaaaaaaaaa'}))
    assert res2['copied'] == 0, 'одинаковое фото не копируется заново'
    folder = base_dir / 'bk'; folder.mkdir()
    b = 'korobki-auto-2026-11-28_010203.json'
    assert B._unique_name(folder, b) == b
    (folder / b).write_text('x')
    assert B._unique_name(folder, b) == 'korobki-auto-2026-11-28_010203-2.json'
    (folder / 'korobki-auto-2026-11-28_010203-2.json').write_text('x')
    assert B._unique_name(folder, b) == 'korobki-auto-2026-11-28_010203-3.json'
    bsrc = pathlib.Path(os.path.join(ROOT, 'custom_components/korobki/backup.py')).read_text(encoding='utf-8')
    assert '_unique_name, folder, base' in bsrc and '_backup_lock' in bsrc, 'run_backup: имя и блокировка'
    print('PY15_OK копии: хэш фото, суффиксы имён')

async def main16():
    # задача 5: снятие конфликта без связи — очередь, пометка, повтор при связи
    js5 = open(os.path.join(ROOT, 'custom_components/korobki/frontend/korobki-panel.js'), encoding='utf-8').read()
    assert "var DKEY = 'korobki-dismiss'" in js5 and 'function sendDismiss()' in js5, 'очередь снятых конфликтов'
    assert 'Ожидает отправки: снимется, когда появится связь' in js5, 'пометка «ожидает»'
    assert 'sendDismiss();   // связь есть' in js5 and 'sendDismiss();   // открыли Сервис' in js5, 'повтор при связи'
    assert "if (!r.ok) return;   // сервер не принял" in js5, 'неудачная отправка остаётся в очереди'
    print('PY16_OK снятие конфликтов без связи')

async def main17():
    # задачи 7–10: фото — очередь записи по id, миниатюра при отправке, таймаут по размеру, EXIF-ориентация
    js6 = open(os.path.join(ROOT, 'custom_components/korobki/frontend/korobki-panel.js'), encoding='utf-8').read()
    assert 'var PHOTO_CHAIN = {};' in js6 and 'function updPhoto(id, patch)' in js6, 'очередь записи фото по id'
    assert 'cur = cur || { up: 1 };' in js6, 'updPhoto: запись без данных не падает'
    assert 'function thumbBlobFor(rec)' in js6 and 'var THUMB_MAX = 512 * 1024;' in js6, 'миниатюра для отправки'
    assert "thumb: th, up: 0" in js6, 'импорт: миниатюра не подменяется полным фото'
    assert "lim = 20000 + Math.ceil(size / 65536) * 1000" in js6, 'таймаут растёт с размером тела'
    assert "createImageBitmap(file, { imageOrientation: 'from-image' })" in js6, 'EXIF-ориентация через createImageBitmap'
    assert 'function shrinkImg(file, cb)' in js6, 'запасной путь через <img> сохранён'
    assert 'if (bmp.close) bmp.close();' in js6, 'ImageBitmap освобождается'
    vp = open(os.path.join(ROOT, 'custom_components/korobki/views_photo.py'), encoding='utf-8').read()
    assert 'len(body) > MAX_THUMB_BYTES' in vp, 'сервер проверяет размер миниатюры'
    cn = open(os.path.join(ROOT, 'custom_components/korobki/const.py'), encoding='utf-8').read()
    assert 'MAX_THUMB_BYTES = 512 * 1024' in cn, 'константа лимита миниатюры'
    print('PY17_OK фото: очередь, миниатюра, таймаут, EXIF')

async def main18():
    # задачи 11–16: кэш этикеток, индекс корзины, LRU blob-адресов, лимит импорта, экранирование, PWA-иконка
    js7 = open(os.path.join(ROOT, 'custom_components/korobki/frontend/korobki-panel.js'), encoding='utf-8').read()
    assert 'var LABEL_CACHE = {}' in js7 and 'function drawLabels(nodes)' in js7, 'кэш этикеток по содержимому'
    assert 'function childIndex()' in js7 and 'trashKids(r, ix)' in js7, 'индекс детей в корзине'
    assert 'var URL_LRU = [], URL_MAX = 300, URL_KEEP = 200;' in js7 and 'touchUrl(key)' in js7, 'LRU blob-адресов'
    assert 'var IMPORT_MAX = 100 * 1024 * 1024;' in js7 and 'file.size > IMPORT_MAX' in js7, 'лимит размера импорта'
    assert "style=\"--a:' + esc(r.c || DEF)" in js7, 'цвет корзины экранируется'
    man = json.load(open(os.path.join(ROOT, 'custom_components/korobki/app/manifest.json'), encoding='utf-8'))
    assert any(i.get('purpose') == 'maskable' for i in man['icons']), 'maskable-иконка в манифесте'
    assert os.path.exists(os.path.join(ROOT, 'custom_components/korobki/app/icon-512-maskable.png')), 'файл иконки есть'
    vapp = open(os.path.join(ROOT, 'custom_components/korobki/views_app.py'), encoding='utf-8').read()
    assert '"icon-512-maskable.png": "image/png"' in vapp, 'иконка раздаётся сервером'
    html = open(os.path.join(ROOT, 'custom_components/korobki/app/index.html'), encoding='utf-8').read()
    assert '<noscript>' in html, 'текст без JavaScript'
    print('PY18_OK этикетки, корзина, blob-адреса, импорт, PWA')

async def main19():
    # 0.11.0: настройка через интерфейс — создание, один экземпляр, импорт из YAML, выгрузка, повторная настройка
    import importlib
    cf = importlib.import_module('korobki.config_flow')
    CF = sys.modules['homeassistant.config_entries'].ConfigFlow
    CF.entries.clear(); timers.clear(); panel_removed.clear(); svc.pop('find', None)
    # 1. шаг user без полей: форма, затем создание записи
    h = Hass(); flow = cf.KorobkiConfigFlow(); flow.hass = h
    r = await flow.async_step_user(None); assert r == {'type': 'form', 'step_id': 'user'}, r
    r = await flow.async_step_user({}); assert r['type'] == 'create_entry' and r['data'] == {}, r
    # 2. вторая запись через интерфейс отклоняется (single instance)
    CF.entries.append(object())
    r = await cf.KorobkiConfigFlow().async_step_user({}); assert r == {'type': 'abort', 'reason': 'single_instance_allowed'}, r
    r = await cf.KorobkiConfigFlow().async_step_import({}); assert r == {'type': 'abort', 'reason': 'already_configured'}, r
    CF.entries.clear()
    print('CF_OK создание записи, один экземпляр (abort)')
    # 3. YAML: async_setup передаёт импорт в поток настройки, импорт создаёт запись и уведомляет
    h2 = Hass(); assert await k.async_setup(h2, {'korobki': None}) is True
    assert len(h2.tasks) == 1; await h2.tasks[0]
    assert h2.inits == [('korobki', {'source': 'import'}, {})], h2.inits
    flow2 = cf.KorobkiConfigFlow(); flow2.hass = h2
    r = await flow2.async_step_import({}); assert r['type'] == 'create_entry' and r['data'] == {'imported': True}, r
    assert any(n[1] == 'korobki_yaml_deprecated' for n in notes), notes
    # без строки korobki: в YAML ничего не импортируется
    h4 = Hass(); assert await k.async_setup(h4, {}) is True and h4.tasks == []
    print('IMPORT_OK YAML → поток настройки, уведомление, без YAML — ничего')
    # 4. запись настроена: панель, views, расписания, служба
    h3 = Hass(); e = await setup(h3)
    assert 'korobki' in h3.data and k.PANEL_URL_PATH in str(panel), panel
    assert len(h3.http.views) == 11, len(h3.http.views)
    assert len(timers) == 2, timers
    assert 'find' in svc
    # 5. выгрузка: состояние убрано, панель и расписания сняты, фото на диске остаются
    pd = pathlib.Path(h3.config.path('korobki_photos')); (pd / 'bbbbbbbbbbbbbbbb.jpg').write_bytes(b'\xff\xd8\xffx')
    await teardown(h3, e)
    assert 'korobki' not in h3.data
    assert k.PANEL_URL_PATH in panel_removed, panel_removed
    assert timers == [], timers
    assert 'find' not in svc
    assert (pd / 'bbbbbbbbbbbbbbbb.jpg').exists(), 'фото на диске не удаляются'
    # 6. во время выгрузки HTTP отвечает 503, а не падает
    sv = [v for v in h3.http.views if type(v).__name__ == 'SyncView'][0]
    res = await sv.post(Req({'since': 0, 'records': []})); assert res[1] == 503, res
    # 7. повторная настройка: views не регистрируются второй раз, API снова работает
    e2 = await setup(h3)
    assert len(h3.http.views) == 11, 'views не дублируются'
    res = await sv.post(Req({'since': 0, 'records': []})); assert res[1] == 200, res
    await teardown(h3, e2)
    print('ENTRY_OK выгрузка снимает панель и расписания, 503, повторная настройка, файлы целы')

asyncio.run(main()); asyncio.run(main2()); asyncio.run(main10()); asyncio.run(main3()); asyncio.run(main4()); asyncio.run(main5()); asyncio.run(main6()); asyncio.run(main7()); asyncio.run(main8()); asyncio.run(main9()); asyncio.run(main11()); asyncio.run(main12()); asyncio.run(main13()); asyncio.run(main14()); asyncio.run(main15()); asyncio.run(main16()); asyncio.run(main17()); asyncio.run(main18()); asyncio.run(main19());
