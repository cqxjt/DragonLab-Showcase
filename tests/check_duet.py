"""Read-only browser checks for the default paired actors and their shared clock."""
from playwright.sync_api import expect


def check_duet(page,url):
    page.set_viewport_size({"width":1366,"height":815})
    page.emulate_media(reduced_motion="no-preference")
    before=page.request.get(url+"/api/matches/1").json()
    page.goto(url+"/?panel=motions&result=draw")
    get=page.locator
    preview=get(".mini-stage")
    expect(preview).to_be_visible()
    page.evaluate("""() => {
      const frames = window.duetFrames = new WeakMap();
      new MutationObserver(changes => {
        for(const {target:c} of changes){
          if(!c.matches('canvas.motion'))continue;
          if(!frames.has(c))frames.set(c,[]);
          const pixels=c.getContext('2d').getImageData(0,0,c.width,c.height).data;
          let count=0;
          for(let i=3;i<pixels.length;i+=64)if(pixels[i]>128)count++;
          frames.get(c).push([c.dataset.frame,c.dataset.sheet,count]);
        }
      }).observe(document.querySelector('.duet'),{attributes:true,attributeFilter:['data-frame'],subtree:true});
    }""")
    def check_cels(canvas,key,wanted):
        frames=canvas.evaluate("c=>duetFrames.get(c)")
        assert frames and [f[0] for f in frames]==list("0123"),(key,frames)
        assert all(sheet==wanted and n>250 for _,sheet,n in frames),(key,frames)
        assert len({f[2] for f in frames})>=3,(key,frames)

    for key,expected,effect,action in [
        ("A",["jade-win","rice-loss"],"star","送星光"),
        ("B",["jade-loss","rice-win"],"rice","分饭团"),
        ("draw",["jade-draw","rice-draw"],"five","再击掌"),
        ("double_loss",["jade-loss","rice-loss"],"sigh","打打气"),
    ]:
        get(f'#modal [data-pose="{key}"]').click()
        expect(get("#modal [data-do=interact]")).to_have_text(action)
        expect(get(f'.mini-stage .exchange[data-exchange="{effect}"]')).to_have_count(1)
        if key=="draw":
            page.wait_for_function("()=>document.querySelector('.mini-stage')?.dataset.beat==='contact'")
        expect(get(".mini-stage .exchange")).to_have_count(0)
        canvas=get(".mini-stage .motion")
        assert canvas.count()==2
        for i,wanted in enumerate(expected):
            check_cels(canvas.nth(i),key,wanted)
        if key in ("A","B"):
            reply,recipient,sheet=("gift",1,"rice-star") if key=="A" else ("share",0,"jade-snack")
            get("#modal [data-do=interact]").click()
            expect(get(f'.mini-stage [data-exchange="{reply}"]')).to_have_count(1)
            expect(get(".mini-stage .exchange")).to_have_count(0)
            check_cels(canvas.nth(recipient),reply,sheet)
            expect(get("#modal [data-do=interact]")).to_have_text("重看结算")
            expect(get(".mini-stage .preview-result")).to_have_text(
                ["胜利","失败"] if key=="A" else ["失败","胜利"])
    # A follow-up is an exchange between the characters and never a new round.
    get("#modal [data-do=interact]").click()
    expect(preview).to_have_attribute("data-beat","approach")
    expect(get('.mini-stage [data-exchange="cheer"]')).to_have_count(1)
    get('#modal [data-pose="awkward"]').click()
    expect(get('.mini-stage [data-exchange="awkward"]')).to_have_count(1)
    expect(get("#modal [data-do=interact]")).to_have_text("和好击掌")
    get("#modal [data-do=reel]").click()
    expect(get('.mini-stage [data-exchange="five"]')).to_have_count(1)
    get('#modal [data-pose="A"]').click()
    expect(get("#modal [data-do=reel]")).to_have_attribute("aria-pressed","false")
    expect(get('.mini-stage [data-exchange="star"]')).to_have_count(1)
    get('#modal [data-pose="B"]').click()
    expect(get('.mini-stage [data-exchange="rice"]')).to_have_count(1)
    expect(get('.mini-stage .exchange')).to_have_count(1)
    get('#modal [data-do=close]').click()
    page.goto(url+"/?panel=replay&match=1&round=2")
    page.wait_for_function("()=>document.querySelector('#stage')?.dataset.beat==='contact'")
    expect(get("#stage [data-do=interact]")).to_have_text("再击掌")
    for w in (390,320,1440):
        page.set_viewport_size({"width":w,"height":830})
        assert page.evaluate("document.body.scrollWidth<=innerWidth+1")
    get("#stage [data-do=interact]").click()
    expect(get("#stage")).to_have_attribute("data-beat","approach")
    get("#timeline [data-idx='4']").click()
    expect(get("#stage .exchange[data-exchange=rice]")).to_have_count(1)
    expect(get("#stage .verdict")).to_have_text(["本轮失败","本轮胜利"])
    get("#stage [data-do=interact]").click()
    expect(get("#stage .exchange[data-exchange=share]")).to_have_count(1)
    expect(get("#stage .exchange")).to_have_count(0)
    assert get("#stage .score").all_text_contents()==["120","150"]
    assert get("#stage .verdict").all_text_contents()==["本轮失败","本轮胜利"]
    assert before==page.request.get(url+"/api/matches/1").json()
    # Keep the event caption and the interactive target separate. Even at
    # 4× the user-triggered reply should finish before the next discussion.
    page.goto(url+"/?panel=replay&match=2&round=4&phase=talk")
    get("#speed").select_option("4")
    get("#controls [data-do=toggle]").click()
    assert get("#stage [data-do=interact]").evaluate("""button=>{
      const box=button.getBoundingClientRect();
      const cue=document.querySelector('#event-cue>div').getBoundingClientRect();
      return box.right<cue.left && button.contains(
        document.elementFromPoint(box.left+box.width/2,box.top+box.height/2));
    }""")
    get("#stage [data-do=interact]").click()
    expect(get('#stage .exchange[data-exchange="share"]')).to_have_count(1)
    expect(get('#stage [data-sheet="jade-snack"]')).to_have_attribute("data-frame","3")
    expect(get("#timeline .current")).to_have_text("4")
    expect(get("#stage .speech")).to_have_count(2)
    get("#controls [data-do=toggle]").click()
    expect(get("#timeline .current")).to_have_text("5")
    expect(get("#stage [data-do=interact],#stage .exchange")).to_have_count(0)
    page.emulate_media(reduced_motion="reduce")
    for i,look in enumerate(("jade","rice")):
        get("#stage .figure").nth(i).click()
        page.set_viewport_size({"width":390,"height":780})
        expect(get("#modal .motion")).to_have_count(0)
        for pose in ("win","draw","loss"):
            get(f'#modal [data-pose="{pose}"]').click()
            expect(get(f'#modal [data-sheet="{look}-{pose}"]')).to_have_attribute("data-frame","3")
            expect(get("#modal .exchange")).to_have_count(0)
        get('#modal [data-pose="idle"]').click()
        expect(get("#modal .motion")).to_have_count(0)
        page.set_viewport_size({"width":1366,"height":815})
        get("#modal [data-do=close]").click()
    # A direct showcase is temporary even if another outfit was saved.
    saved=page.evaluate("""()=>{
      const choice=JSON.stringify({dragon:'classic',whale:'classic'});
      localStorage.setItem('dragonlab-looks-v1',choice);
      return choice;
    }""")
    page.goto(url+"/?panel=motions&duet=1")
    expect(get('#modal [data-do=reel]')).to_have_attribute("aria-pressed","false")
    expect(get('.mini-stage [data-sheet="jade-win"]')).to_have_attribute("data-frame","3")
    expect(get(".mini-stage .exchange")).to_have_count(0)
    for width in (320,390,550,551,701,1366):
        page.set_viewport_size({"width":width,"height":760})
        assert get("#modal").evaluate("d=>d.scrollWidth<=d.clientWidth+1"),width
    get("#modal [data-do=close]").click()
    assert page.evaluate("localStorage.getItem('dragonlab-looks-v1')")==saved
    expect(get("#stage .figure.classic")).to_have_count(2)
    print("PASS: eight four-cel sequences, high five, two-way gifts, truce and interrupted playback")
