#!/usr/bin/env python3
"""V2.2: genuine random draw, with append-only redraw records."""
import argparse, json, random, secrets, sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
MAJOR = '愚人 魔术师 女祭司 皇后 皇帝 教皇 恋人 战车 力量 隐士 命运之轮 正义 倒吊人 死神 节制 恶魔 高塔 星星 月亮 太阳 审判 世界'.split()
DECK = MAJOR + [s+r for s in ['权杖','圣杯','宝剑','星币'] for r in '一 二 三 四 五 六 七 八 九 十 侍从 骑士 王后 国王'.split()]
GROUPS = ['壹','贰','叁']
assert len(DECK) == len(set(DECK)) == 78

def validate(data):
    groups = data['groups']
    if [g['group'] for g in groups] != GROUPS or any(len(g['cards']) != 3 for g in groups):
        raise ValueError('必须依序为壹贰叁，每组3张')
    cards = [c for g in groups for c in g['cards']]
    if len({c['name'] for c in cards}) != 9 or any(c['name'] not in DECK or c['orientation'] not in ('正位','逆位') for c in cards):
        raise ValueError('牌面重复、非标准牌或正逆位非法')
    return groups

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--previous',type=Path,help='重抽前记录')
    p.add_argument('--group',choices=GROUPS,help='仅重抽指定组')
    p.add_argument('--reason',help='用户要求或规则/程序故障的原因')
    a=p.parse_args()
    if a.output.exists(): p.error('拒绝覆盖旧记录，请使用新文件名')
    if (a.previous and not a.reason) or (not a.previous and (a.group or a.reason)): p.error('重抽需 --previous 和 --reason')
    seed=secrets.randbits(128); rng=random.Random(seed)
    old=json.loads(a.previous.read_text(encoding='utf-8')) if a.previous else None
    if old: validate(old)
    def cards(pool,n):
        return [{'name':c,'orientation':rng.choice(['正位','逆位'])} for c in rng.sample(pool,n)]
    if a.group:
        locked={c['name'] for g in old['groups'] if g['group']!=a.group for c in g['cards']}
        new=cards([c for c in DECK if c not in locked],3)
        groups=[{'group':g['group'],'cards':new if g['group']==a.group else g['cards']} for g in old['groups']]
    else:
        drawn=cards(DECK,9); groups=[{'group':g,'cards':drawn[i*3:i*3+3]} for i,g in enumerate(GROUPS)]
    result={'draw_time':datetime.now(timezone(timedelta(hours=8))).isoformat(),'seed':str(seed),'python_version':sys.version.split()[0],'deck':'Rider–Waite–Smith 78','method':'sample_without_replacement; independent_orientation_50_50','groups':groups}
    if old: result['redraw']={'scope':a.group or 'all','reason':a.reason,'previous_file':str(a.previous),'previous_result':old}
    validate(result); a.output.parent.mkdir(parents=True,exist_ok=True)
    with a.output.open('x',encoding='utf-8') as f: json.dump(result,f,ensure_ascii=False,indent=2)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__': main()
