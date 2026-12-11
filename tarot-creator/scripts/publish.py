#!/usr/bin/env python3
"""Draft, approve, render and package a V2.2 issue. Approval is a human gate."""
import argparse, hashlib, json, os, re, shutil, tempfile, zipfile
from pathlib import Path
from functools import lru_cache
from draw import validate, GROUPS
DISCLAIMER='大众能量，仅供参考'
FEATURE_TITLE='看看有没有说中你'
FEATURE_INTRO='以下是趣味对照线索，符合其中几条即可。'

def read(p): return json.loads(p.read_text(encoding='utf-8'))
def write(p,x): p.write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf-8')
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def text(p,s): p.write_text(s,encoding='utf-8')
def check_string(v,label):
    if not isinstance(v,str) or not v.strip() or '\n' in v: raise ValueError(f'{label} 必须为非空单行字符串')
    return v

def load(root):
    rec=root/'records'; cp=rec/'content.json'; c=read(cp)
    draw_name=c.get('draw_file','抽牌记录.json')
    if Path(draw_name).name!=draw_name: raise ValueError('draw_file 须为 records 下文件名')
    dp=rec/draw_name; d=read(dp); gs=validate(d)
    for key in ['title','reading_title','post_body','pinned_comment','date']: 
        if key=='post_body':
            if not isinstance(c[key],str) or not c[key].strip(): raise ValueError('正文为空')
        else: check_string(c[key],key)
    if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',c['date']): raise ValueError('日期须为 YYYY-MM-DD')
    if DISCLAIMER not in c['post_body']: raise ValueError('正文缺少参考声明')
    if not isinstance(c['tags'],list) or not 3<=len(c['tags'])<=6: raise ValueError('标签默认3–6个')
    for t in c['tags']: check_string(t,'标签')
    if [g['id'] for g in c['groups']]!=GROUPS: raise ValueError('组别须为壹贰叁')
    alltext=[c['title'],c['reading_title'],c['post_body'],c['pinned_comment'],*c['tags']]
    for g,dg in zip(c['groups'],gs):
        for k in ['name','image','closing']: check_string(g[k],k)
        if Path(g['image']).name!=g['image']: raise ValueError('image 须为 originals 下文件名')
        if g['cards']!=dg['cards']: raise ValueError(f'{g["id"]}牌面与抽牌记录不一致')
        ob,su=g['objective'],g['subjective']
        if (len(ob),len(su)) not in [(3,3),(4,2),(4,3)]: raise ValueError('客观/主观条数不合规')
        if not isinstance(g['interpretation'],list) or not g['interpretation']: raise ValueError('缺少解读段落')
        for t in [*ob,*su,*g['interpretation'],g['closing']]: check_string(t,'组内正文')
        alltext += [g['name'],*ob,*su,*g['interpretation'],g['closing']]
    corpus='\n'.join(alltext)
    if re.search(r'不是[^。！？\n]{0,100}而是|反而|更愿意|接住|CoolKids',corpus,re.I): raise ValueError('发布文案含禁用句式或名称，请人工修改')
    return c,d,{'content_sha256':digest(cp),'draw_sha256':digest(dp)}

def cards(g): return '｜'.join(x['name']+x['orientation'] for x in g['cards'])
def markdown(c,d,manifest=None):
    s=[f'# {c["date"][2:].replace("-","")}-{c["title"]}', '', '## 发布标题',c['title'],'','## 发布正文',c['post_body'],'']
    for g in c['groups']:
        bounds=manifest['ranges'][g['id']] if manifest else None
        s.append(f'{g["id"]}｜{g["name"]}（P{bounds[0]}–P{bounds[1]}）' if bounds else f'{g["id"]}｜{g["name"]}（页码待排版）'); s.append('')
    s+=[' '.join('#'+t.lstrip('#') for t in c['tags']),'','## 置顶评论',c['pinned_comment'],'','## 三组解读','']
    for g in c['groups']:
        s += [f'### {g["id"]}｜{g["name"]}',DISCLAIMER,'',f'牌面：{cards(g)}','',f'#### {FEATURE_TITLE}',FEATURE_INTRO,'']
        s += ['- '+t for t in g['objective']+g['subjective']]
        s += ['',f'#### {c["reading_title"]}','', '\n\n'.join(g['interpretation']),'','#### 我想说的是','',g['closing'],'']
    s+=['## 图片顺序','']
    if manifest:
        s += [f'- P{x["page"]:02d}：{x["file"]}' for x in manifest['images']]
    else: s+=['- 预计10–13张，P1三联图，其余依壹贰叁组代表图及文字页排列；实际页数待定。']
    s+=['','## 内部复查（无需发布）','', '### 选题与来源',str(c.get('topic_notes','待补充')),'','### 抽牌记录','```json',json.dumps(d,ensure_ascii=False,indent=2),'```','']
    for g in c['groups']:
        s += [f'### {g["id"]}组复查',f'客观型{len(g["objective"])}条，主观型{len(g["subjective"])}条。',str(g.get('analysis','待补充牌意映射与特征依据')),'']
    s += ['### 发布前检查','- 机器校验与人工质检见 records/发布前检查.json（最终制作后生成）。','- 大众占卜为娱乐与反思；传统象征不等同于个人事实。','']
    return '\n'.join(s)

def render(root,c,d,hashes):
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    W,H=1080,1440; margin=76; width=928; bottom=1330
    ink='#171717'; gray='#77736F'; purple='#DDD1F8'; gold='#B78118'
    candidates=[('/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc','/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',2),('/System/Library/Fonts/PingFang.ttc','/System/Library/Fonts/PingFang.ttc',0)]
    reg=os.getenv('TAROT_FONT_REGULAR'); bold=os.getenv('TAROT_FONT_BOLD'); idx=int(os.getenv('TAROT_FONT_INDEX','0'))
    if not reg:
        for r,b,i in candidates:
            if Path(r).exists() and Path(b).exists(): reg,bold,idx=r,b,i; break
    if not reg: raise RuntimeError('未找到中文字体，请设置 TAROT_FONT_REGULAR、TAROT_FONT_BOLD、TAROT_FONT_INDEX')
    bold=bold or reg
    @lru_cache(None)
    def font(size,b=False): return ImageFont.truetype(bold if b else reg,size,index=idx)
    @lru_cache(None)
    def advance(c,s,b): return font(s,b).getlength(c)
    punct=set('，。！？；：、）】》」』”’％…')
    def wrap(t,s,w,force=False):
        line=[]; n=0; rows=[]
        for i,part in enumerate(t.split('**')):
            b=force or i%2==1
            for ch in part:
                a=advance(ch,s,b)
                if n+a>w and line:
                    if ch in punct and len(line)>1:
                        last=line.pop(); rows.append(line); line=[last]; n=advance(last[0],s,last[1])
                    else: rows.append(line); line=[]; n=0
                line.append((ch,b)); n+=a
        if line: rows.append(line)
        return rows
    def draw_rows(draw,rows,x,y,s,lh):
        for row in rows:
            xx=x
            for ch,b in row:
                draw.text((xx,y+s),ch,font=font(s,b),fill=ink,anchor='ls'); xx+=advance(ch,s,b)
            y+=lh
        return y
    def heading(draw,t,y):
        rows=wrap(t,50,width,True)
        for row in rows:
            w=sum(advance(ch,50,b) for ch,b in row)
            draw.rounded_rectangle((margin-3,y+27,margin+w+5,y+55),radius=7,fill=purple)
            y=draw_rows(draw,[row],margin,y,50,69)
        return y+10
    def blank(group):
        im=Image.new('RGB',(W,H),'white'); dr=ImageDraw.Draw(im)
        dr.line((76,75,60,91,76,107),fill=gold,width=5,joint='curve'); dr.text((91,67),'备忘录',font=font(34),fill=gold,anchor='lt')
        dr.ellipse((971,69,1005,103),outline=gold,width=3)
        for xx in (980,988,996): dr.ellipse((xx,84,xx+3,87),fill=gold)
        dr.line((76,128,1004,128),fill='#F0EEEB',width=2)
        return im,dr
    def fit(path,sz):
        with Image.open(path) as im: return ImageOps.fit(ImageOps.exif_transpose(im).convert('RGB'),sz,method=Image.Resampling.LANCZOS)
    orig=root/'records/originals'; paths=[orig/g['image'] for g in c['groups']]
    if len(set(paths))!=3: raise ValueError('三组需独立原图')
    for p in paths:
        with Image.open(p) as im: im.verify()
    cover=Image.new('RGB',(W,H),'#F4E9DA'); dr=ImageDraw.Draw(cover)
    dr.text((76,78),'TAROT / '+c['date'][:7].replace('-','.'),font=font(25),fill='#80574A',anchor='lt'); dr.text((1004,78),'大众占卜',font=font(28),fill='#80574A',anchor='rt'); dr.line((76,132,1004,132),fill='#C4A68D',width=2)
    for s in [80,72,64,56,48]:
        rows=wrap(c['title'],s,width,True)
        if len(rows)*(s+15)<=325: break
    else: raise ValueError('封面标题过长，需修改并重新确认')
    draw_rows(dr,rows,margin,178,s,s+15)
    dr.text((76,527),'凭第一眼的直觉，选择最吸引你的那张图。',font=font(34),fill='#755344',anchor='lt')
    for i,(p,g) in enumerate(zip(paths,c['groups'])):
        x=76+i*315; y=610; cover.paste(fit(p,(298,565)),(x,y)); dr.rectangle((x+10,y+490,x+71,y+555),fill='#F4E9DA'); dr.text((x+40,y+500),g['id'],font=font(42,True),fill='#57271F',anchor='mt')
        if font(34,True).getlength(g['name'])>298: raise ValueError('组名过长')
        dr.text((x+149,1205),g['name'],font=font(34,True),fill='#57271F',anchor='mt')
    dr.line((76,1280,1004,1280),fill='#C4A68D',width=2); dr.text((76,1312),DISCLAIMER,font=font(29),fill='#80574A',anchor='lt')
    items=[('三联选组图',cover,[])]; ranges={}
    for g,p in zip(c['groups'],paths):
        group=g['id']+'｜'+g['name']; start=len(items)+1; items.append((g['id']+'组-代表图',fit(p,(W,H)),[]))
        pages=[]; im,dr=blank(group); y=160; heads=[]
        def new_page():
            nonlocal im,dr,y,heads
            pages.append((im,heads)); im,dr=blank(group); y=160; heads=[]
            y=draw_rows(dr,wrap(group,38,width,True),margin,y,38,55)+11
        def block(t,s=42,lh=65,bullet=False,gap=30):
            nonlocal y
            x=margin+38 if bullet else margin; w=width-48 if bullet else width; rows=wrap(t,s,w)
            if y+len(rows)*lh+gap>bottom and y>230 and not (heads and getattr(block,'after_heading',False)): new_page()
            block.after_heading=False
            if bullet: dr.ellipse((margin+3,y+15,margin+14,y+26),fill='#8C70B4')
            while rows:
                n=(bottom-y-gap)//lh
                if n<=0: new_page(); continue
                take=rows[:n]; rows=rows[n:]; y=draw_rows(dr,take,x,y,s,lh)
                if rows: new_page()
            y+=gap
        def section(t,first,s=42,lh=65):
            nonlocal y
            # avoid isolated headings; long paragraphs may span pages without repeating title
            need=len(wrap(t,50,width,True))*69+10+min(2,len(wrap(first,s,width)))*lh
            if y+need>bottom: new_page()
            y=heading(dr,t,y); heads.append(t); block.after_heading=True
        y=draw_rows(dr,wrap(group,56,width,True),margin,y,56,70)
        y=draw_rows(dr,wrap(DISCLAIMER,30,width),margin,y,30,46)
        block('**牌面：**'+cards(g),38,50,gap=14)
        section(FEATURE_TITLE,FEATURE_INTRO,30,46); block(FEATURE_INTRO,30,46,gap=8)
        for t in g['objective']+g['subjective']: block(t,38,55,True,8)
        new_page()  # 解读起始页保持清晰分区
        section(c['reading_title'],g['interpretation'][0]);
        for t in g['interpretation']: block(t)
        section('我想说的是',g['closing']); block(g['closing'],gap=0)
        pages.append((im,heads))
        for j,(page,hh) in enumerate(pages,1): items.append((g['id']+'组-文字'+f'{j:02d}',page,hh))
        ranges[g['id']]=[start,len(items)]
        expected=[FEATURE_TITLE,c['reading_title'],'我想说的是']
        if [x for _,hh in pages for x in hh]!=expected: raise ValueError('小节标题顺序/重复校验失败')
    total=len(items)
    if total>18: raise ValueError(f'{total}张超过默认18张上限；请优化分页或经用户确认缩稿')
    rec=root/'records'; out=root/'images'; manifest={'total':total,'ranges':ranges,'images':[],'approved':hashes}
    # build separately; retain previous versions
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        staging=Path(tmp)/'images'; staging.mkdir()
        thumb=Image.new('RGB',(4*270,((total+3)//4)*380),'#D9D9D9'); dt=ImageDraw.Draw(thumb)
        for j,(label,im,hh) in enumerate(items,1):
            if '文字' in label: ImageDraw.Draw(im).text((1004,1378),f'{j:02d} / {total:02d}',font=font(24),fill=gray,anchor='rt')
            name=f'P{j:02d}-{label}.png'; im.save(staging/name,optimize=True)
            with Image.open(staging/name) as ck: assert ck.size==(W,H); ck.verify()
            manifest['images'].append({'page':j,'file':name,'headings':hh,'sha256':digest(staging/name)})
            preview=im.copy(); preview.thumbnail((255,340)); x=(j-1)%4*270+7; yy=(j-1)//4*380+7; thumb.paste(preview,(x,yy)); dt.text((x,yy+342),f'P{j:02d}',font=font(20),fill=ink)
        if out.exists():
            backup=rec/'versions'; backup.mkdir(exist_ok=True); n=1
            while (backup/f'images-v{n}').exists(): n+=1
            shutil.move(str(out),str(backup/f'images-v{n}'))
        shutil.move(str(staging),str(out))
        thumb.save(root/'预览.png')
    write(rec/'图片清单.json',manifest)
    write(rec/'发布前检查.json',{'machine':{'牌面合法且唯一':True,'文稿与抽牌记录摘要一致':True,'特征数量合法':True,'图片数量尺寸及解码':True,'小节标题顺序及唯一性':True,'页码范围生成':True},'visual_review':{'status':'待人工核验','notes':''},'editorial_review':{'status':'待人工核验','notes':''},'limitations':[]})
    text(root/(root.name+'.md'),markdown(c,d,manifest))
    print('渲染完成',total,'张；组别页码',ranges,'；人工质检待完成')

def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('action',choices=['draft','approve','render','package']); ap.add_argument('run',type=Path); a=ap.parse_args(); root=a.run.resolve(); rec=root/'records'; c,d,h=load(root); draft=root/(root.name+'-初稿.md'); approval=rec/'确认记录.json'
    if a.action=='draft':
        if draft.exists() and draft.read_text(encoding='utf-8')!=markdown(c,d):
            vs=rec/'versions'; vs.mkdir(exist_ok=True); i=1
            while (vs/f'初稿-v{i}.md').exists(): i+=1
            shutil.copy2(draft,vs/f'初稿-v{i}.md')
        text(draft,markdown(c,d)); print(draft); return
    if a.action=='approve':
        if not draft.exists() or draft.read_text(encoding='utf-8')!=markdown(c,d): raise ValueError('当前初稿未生成或已不一致；先 draft 并让用户确认')
        if approval.exists() and read(approval).get('hashes')!=h:
            vs=rec/'versions'; vs.mkdir(exist_ok=True); i=1
            while (vs/f'确认-v{i}.json').exists(): i+=1
            shutil.copy2(approval,vs/f'确认-v{i}.json')
        write(approval,{'hashes':h,'draft_sha256':digest(draft),'source':'调用者已获得用户确认；脚本无法独立验证对话'}); print('已记录确认摘要'); return
    if not approval.exists() or read(approval)['hashes']!=h or not draft.exists() or read(approval)['draft_sha256']!=digest(draft): raise ValueError('稿件或抽牌已变化，须重新生成初稿并经用户确认')
    if a.action=='render': render(root,c,d,h); return
    manifest=read(rec/'图片清单.json'); final=root/(root.name+'.md'); expected=markdown(c,d,manifest)
    if manifest['approved']!=h or final.read_text(encoding='utf-8')!=expected: raise ValueError('最终稿或图文清单与确认稿不一致')
    names={m['file'] for m in manifest['images']}
    if len(names)!=manifest['total'] or names!={p.name for p in (root/'images').glob('*.png')}: raise ValueError('图片数量/清单不一致')
    for m in manifest['images']:
        if digest(root/'images'/m['file'])!=m['sha256']: raise ValueError('图片发生改动，请重新渲染')
    qa=read(rec/'发布前检查.json'); pending=[k for k in ['visual_review','editorial_review'] if qa[k]['status']!='通过']
    if pending: print('注意：人工质检未通过或未完成，交付时须注明：',pending)
    z=root.parent/(root.name+'.zip'); i=2
    while z.exists(): z=root.parent/(root.name+f'-v{i}.zip'); i+=1
    with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
        for p in sorted(root.rglob('*')):
            if p.is_file() and 'versions' not in p.relative_to(root).parts: f.write(p,Path(root.name)/p.relative_to(root))
    with zipfile.ZipFile(z) as f:
        if f.testzip() is not None: raise ValueError('ZIP 校验失败')
    print(z)
if __name__=='__main__': main()
