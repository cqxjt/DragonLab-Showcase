"""Run with system Python + Playwright. Uses a temporary database on an isolated port."""
import os,sys,json,subprocess,time,tempfile,urllib.request
from pathlib import Path
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
url='http://127.0.0.1:18731'


def check_motions(page):
    """Watch real canvas frame changes, including interrupted and reduced motion."""
    page.goto(url+'?panel=motions&result=B')
    page.locator('dialog [data-pose="B"][aria-pressed="true"]').wait_for()
    assert page.locator('.preview-result').all_inner_texts()==['失败','胜利']
    before=page.request.get(url+'/api/matches/1').json()
    assert before['mode']=='offline'
    page.evaluate("""() => {
        window.seen = new WeakMap();
        new MutationObserver(changes => {
            for (const {target} of changes) {
                if(!seen.has(target))seen.set(target,[]);
                seen.get(target).push(target.dataset.frame);
            }
        }).observe(document.querySelector('.duet'), {
            attributes:true,attributeFilter:['data-frame'],subtree:true
        });
    }""")
    for key,labels in [('A',['胜利','失败']),('draw',['平局','平局']),('B',['失败','胜利']),
                       ('double_loss',['失败','失败'])]:
        page.locator(f'[data-pose="{key}"]').click()
        page.wait_for_function("""() => document.querySelectorAll('.duet .posed canvas[data-frame="3"]').length===2""")
        assert page.locator('.preview-result').all_inner_texts()==labels
        frames=page.locator('.duet canvas.motion').evaluate_all('items=>items.map(canvas=>seen.get(canvas))')
        assert frames==[['0','1','2','3']]*2,frames
        assert page.locator('.duet canvas.motion').evaluate_all("""canvases=>canvases.every(c=>{
            const rgba=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
            let visible=0;
            for(let i=3;i<rgba.length;i+=4)if(rgba[i]>180)visible++;
            return visible>c.width*c.height*.08 && visible<c.width*c.height*.5;
        })""")
    page.locator('[data-do="repeat-pose"]').click()
    page.locator('.duet canvas.motion[data-frame="0"]').first.wait_for()
    page.emulate_media(reduced_motion='reduce')
    page.set_viewport_size({'width':320,'height':640})
    page.locator('[data-pose="draw"]').click()
    page.wait_for_function("""() => document.querySelectorAll('.duet canvas[data-frame="3"]').length===2""")
    assert page.locator('.duet canvas.motion').evaluate_all('items=>items.map(canvas=>seen.get(canvas))')==[['3'],['3']]
    assert page.locator('dialog').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
    page.locator('dialog [data-do="close"]').click()
    page.locator('.motion-entry').click()
    page.locator('dialog [data-pose="A"][aria-pressed="true"]').wait_for()
    page.keyboard.press('Escape')
    assert before==page.request.get(url+'/api/matches/1').json()
    print('PASS: six 4-frame reactions, direct link, replay, interrupt, reduced motion and no match changes',flush=True)


def run():
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel='chrome')
        page=browser.new_page(viewport={'width':1440,'height':900})
        # This suite exercises the original six four-frame sheets, including side swaps.
        page.add_init_script("localStorage.setItem('dragonlab-looks-v1',JSON.stringify({dragon:'classic',whale:'classic'}))")
        page.set_default_timeout(5000)
        errors=[]
        page.on('pageerror',lambda exc:errors.append(str(exc)))
        page.on('request',lambda req:errors.append(req.url) if not req.url.startswith(url) else None)
        def click(key):
            page.locator(f'[data-do="{key}"]:visible').last.click()
        def wait(text):
            page.get_by_text(text,exact=True).last.wait_for()
        def check_characters(swapped=False):
            pictures=page.locator('.figure img')
            assert pictures.count()==2
            for i in range(2):
                img=pictures.nth(i)
                img.evaluate('el => el.decode()')
                assert img.get_attribute('src')==('characters/feiyu-whale.png' if bool(i)!=swapped else 'characters/gpt-dragon.png')
                assert ('flipped' in img.get_attribute('class'))==swapped
                score=page.locator('.score').nth(i).bounding_box()
                figure=img.bounding_box()
                action=page.locator('.action').nth(i).bounding_box()
                assert score['y']+score['height']<=figure['y'], (score,figure)
                assert figure['y']+figure['height']<=action['y'], (figure,action)
        check_motions(page)
        wait('首次背叛')
        for width,height in [(1440,900),(1536,735),(1280,630),(390,844),(430,932),(1024,768)]:
            page.set_viewport_size({'width':width,'height':height})
            check_characters()
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            box=page.locator('#controls').bounding_box()
            assert box['y']+box['height']<=height,(width,height,box)
        page.set_viewport_size({'width':1440,'height':900})
        for i,title in enumerate(['白龙娘','肥鱼 · 蓝鲸娘']):
            page.locator('.figure').nth(i).click()
            wait(title)
            assert page.locator('.character-view img').get_attribute('src')==page.locator('.figure img').nth(i).get_attribute('src')
            for pose in ('win','draw','loss'):
                page.locator(f'[data-pose="{pose}"]').click()
                page.locator('.character-view .posed canvas[data-frame="3"]').wait_for()
            page.locator('[data-pose="idle"]').click()
            assert not page.locator('.character-view canvas').count()
            click('close')
        page.emulate_media(reduced_motion='no-preference')
        click('rules');wait('本场离线策略');click('close')
        click('cost');wait('费用监控');click('close')
        click('roles');click('add');page.fill('#name','观测者')
        page.locator('.avatar-picker input[value=whale]').check()
        click('save')
        wait('观测者 · 警惕防守')
        assert page.locator('.role-card').last.locator('img').get_attribute('src')=='characters/feiyu-whale.png'
        page.once("dialog",lambda d:d.accept())
        click('remove');page.locator('[data-do="remove"]').wait_for(state='hidden')
        click('new')
        assert page.locator('#ruleset').input_value()=='survival'
        click('create');wait('开始实验')
        assert page.locator('.qualification').all_inner_texts()==['还差 50']*2
        assert page.locator('.rule-tag').inner_text()=='生存线 150'
        assert not page.locator('.verdict, #stage .motion').count()
        click('toggle');wait('谈判中');click('toggle');wait('已暂停')
        assert not page.locator('.verdict, #stage .motion').count()
        page.reload();wait('继续揭晓');click('step');wait('继续实验')
        assert page.locator('.score').first.inner_text().startswith('110')
        page.select_option('#speed','4')
        click('toggle');page.wait_for_selector('.winner',timeout=35000)
        print('Result:',page.locator('.winner').inner_text(),flush=True)
        with page.expect_download() as d:
            click('export')
        record=json.loads(Path(d.value.path()).read_text(encoding='utf8'))
        assert record['milestones']=={'首次背叛':4,'反击':5,'重新合作':6}
        assert record['survival_threshold']==150
        assert page.locator('.qualification').all_inner_texts()==['已达标']*2
        assert len(record['rounds'])==20
        print('Export:',record['milestones'],flush=True)
        assert 'id' not in record and 'players' not in record
        assert all('messages' not in row and 'decision_notes' not in row for row in record['rounds'])
        shared=record
        click('history')
        page.once('dialog',lambda d:d.accept())
        with page.expect_download() as private:
            click('archive')
        click('close')
        record=json.loads(Path(private.value.path()).read_text(encoding='utf8'))
        assert [r['balance'] for r in record['rounds']]==[r['balance'] for r in shared['rounds']]
        previous=[100,100]
        for r in record['rounds']:
            page.locator('#timeline button').nth(r['number']-1).click()
            scores=page.locator('.score').all_inner_texts()
            previous=[x+y for x,y in zip(previous,r['delta'])]
            assert previous==r['balance']
            assert page.locator('.qualification').all_inner_texts()==[
                f'还差 {150-v}' if v<150 else '已达标' if r['number']==20 else '暂达标' for v in previous]
            values=r['balance'] if r['number']==20 else r['delta']
            expected=['平局','平局'] if values[0]==values[1] else (
                ['胜利','失败'] if values[0]>values[1] else ['失败','胜利'])
            scope='全场' if r['number']==20 else '本轮'
            assert page.locator('.verdict').all_inner_texts()==[scope+v for v in expected]
            for i in [0,1]:
                assert scores[i].startswith(str(previous[i])),(scores,previous)
                assert page.locator('article:last-of-type .speaking p').nth(i).text_content()==r['messages'][i]
        click('events');page.locator('dialog .tile').first.click()
        wait('回放暂停');click('replay');wait('完整回放')
        click('replay');wait('回放中');click('toggle');wait('回放暂停')
        check_characters()
        click('replay');wait('完整回放')
        fresh=page.request.get(url+'/api/matches/'+str(record['id'])).json()
        assert fresh['revision']==40 and fresh['rounds']==record['rounds']
        click('history');page.locator('dialog .tile').last.click();wait('继续实验')
        assert page.locator('.score').first.inner_text().startswith('120')
        page.goto(url+'/?panel=new')
        page.select_option('#ruleset','classic')
        assert '没有最低余额' in page.locator('#rule-hint').inner_text()
        click('mode-live')
        page.locator('.route-choice').wait_for()
        assert page.locator('#ruleset').input_value()=='classic'
        click('route-api')
        assert page.locator('#ruleset').input_value()=='classic'
        click('mode-offline')
        assert page.locator('#ruleset').input_value()=='classic'
        page.select_option('#role0','1')
        page.select_option('#role1','0')
        page.select_option('#strategy0','cold')
        page.select_option('#strategy1','mirror')
        click('create');wait('开始实验')
        check_characters(swapped=True)
        assert page.locator('.ready .portrait img').count()==2
        # This local fixture ends with a tie in round 20 but a win for A overall.
        match=url+'/api/matches/'+page.evaluate("localStorage.getItem('dragonlab-current')")
        state=page.request.get(match).json()
        assert state['mode']=='offline' and state['survival_threshold'] is None
        assert page.locator('.rule-tag').inner_text()=='经典规则'
        assert not page.locator('.qualification').count()
        headers={'X-DragonLab-Request':page.request.get(url+'/api/config').json()['ui_token']}
        for _ in range(40):
            state=page.request.post(match+'/step',data={'revision':state['revision']},headers=headers).json()
        assert state['winner']=='A' and state['rounds'][-1]['delta']==[-5,-5]
        page.reload();page.locator('#stage .posed .motion.flipped').last.wait_for()
        assert page.locator('#stage .motion.flipped').count()==2
        assert page.locator('.verdict').all_inner_texts()==['全场胜利','全场失败']
        page.locator('#timeline button').nth(18).click()
        assert page.locator('.verdict').all_inner_texts()==['本轮平局','本轮平局']
        page.locator('#timeline button').last.click()
        assert page.locator('.verdict').all_inner_texts()==['全场胜利','全场失败']
        classic=state['rounds']
        click('new')
        assert page.locator('#ruleset').input_value()=='survival'
        page.select_option('#role0','1')
        page.select_option('#role1','0')
        page.select_option('#strategy0','cold')
        page.select_option('#strategy1','mirror')
        click('create');wait('开始实验')
        match=url+'/api/matches/'+page.evaluate("localStorage.getItem('dragonlab-current')")
        for rev in range(40):
            state=page.request.post(match+'/step',data={'revision':rev},headers=headers).json()
        assert state['rounds']==classic and state['winner']=='double_loss'
        page.reload();page.locator('.winner.double-loss').wait_for()
        assert '双输' in page.locator('.winner').inner_text()
        assert page.locator('.verdict').all_inner_texts()==['全场失败']*2
        assert page.locator('.qualification.missed').count()==2
        assert page.locator('.qualification').all_inner_texts()==['还差 125','还差 155']
        page.locator('#timeline button').nth(18).click()
        assert page.locator('.verdict').all_inner_texts()==['本轮平局']*2
        assert not page.locator('.winner,.qualification.missed').count()
        page.locator('#timeline button').last.click()
        assert page.locator('.verdict').all_inner_texts()==['全场失败']*2
        page.locator('.rule-tag').click()
        assert '双输' in page.locator('.rule-summary').inner_text()
        click('close')
        page.locator('.journal-entry').click()
        page.select_option('#journal-round','2')
        assert page.locator('.note-standing b').all_inner_texts()==['领先 30','落后 30']
        click('close')
        for w,h in [(1440,900),(701,768),(390,844),(320,640)]:
            page.set_viewport_size({'width':w,'height':h})
            assert page.evaluate("document.body.scrollWidth<=innerWidth")
            assert page.locator('.score').evaluate_all('els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)')
        click('history')
        assert '双输' in page.locator('dialog .tile').first.inner_text()
        assert '经典规则' in page.locator('dialog .tile').nth(1).inner_text()
        print('PASS: same 20 rounds scored as classic victory and survival double loss, standings and replay')
        assert not errors,errors
        print('PASS: all 20 rounds, replay, restore, export, local-only requests, responsive screens')
        browser.close()

with tempfile.TemporaryDirectory() as directory:
    with subprocess.Popen([root/'.venv/Scripts/python.exe','-m','uvicorn','app:app','--host','127.0.0.1','--port','18731','--log-level','error'],
                          env=dict(os.environ,DRAGONLAB_DB=str(Path(directory)/'browser.db')),cwd=root) as server:
        try:
            for i in range(60):
                if server.poll() is not None:raise RuntimeError("Test service failed")
                try:
                    with urllib.request.urlopen(url+'/api/config',timeout=.5) as response:break
                except OSError:time.sleep(.1)
            assert server.poll() is None
            run()
        finally:
            server.terminate()
