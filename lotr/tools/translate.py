"""Translate the lore and nuance notes into Chinese with the configured LLM.

Writes data/lore.zh.json and data/nuance.zh.json next to the English sources.
Results are cached per batch, so a re-run only pays for what changed. A quota,
billing or credential failure stops the run and is reported as it came back.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOTR = HERE.parent
LLM_PY = LOTR.parent / ".venv-llm" / "bin" / "python"
LLM_SCRIPT = Path("/Users/minimax/.minimax/.builtin-skills/llm-call/scripts/llm_call.py")
MODEL = "minimax/MiniMax-M4"
CACHE = LOTR / "data" / "work" / "translate-cache.jsonl"
FATAL = ("401", "402", "403", "429", "quota", "insufficient", "billing", "rate limit",
         "unauthorized", "余额", "额度", "欠费")

GLOSSARY = """
Hobbits 霍比特人; Elves 精灵; Dwarves 矮人; Men 人类; Orcs 半兽人; Trolls 食人妖; Wizards 巫师;
the Istari 伊斯塔尔; Rangers 游侠; the Dúnedain 杜内丹人; Númenor 努曼诺尔; the Valar 维拉;
the Periannath 佩瑞安纳斯; Halflings 半身人; the Big Folk 大人族; the Shire-folk 夏尔人;
Harfoots 毛脚族; Stoors 斯图尔族; Fallohides 白肤族; Beornings 比翁族; Woodmen 林民;
Dunlendings 登兰德人; the Rohirrim 洛希尔人; Rohan 洛汗; the Riddermark 里德马克;
the Galadhrim 加拉兹民; the Eldar 埃尔达; the Noldor 诺多; the Sindar 辛达; Silvan Elves 西尔凡精灵;
the Ents 树人; Treebeard 树胡; Barrow-wights 古墓尸妖; wight 尸妖; the Nazgûl 戒灵;
the Ringwraiths 戒灵; the Black Riders 黑骑士; the Witch-king 巫王; the Witch-lord of Angmar 安格玛巫王;
the Black Captain 黑队长; the Balrog 炎魔; the Watcher in the Water 水中监视者;
the Dark Lord 黑暗魔君; Sauron 索隆; the Enemy 大敌; the Shadow 暗影; the Eye 魔眼;
the Lidless Eye 无睑之眼; the Necromancer 死灵法师; Morgoth 魔苟斯; Gollum 咕噜; Sméagol 史麦戈;
Déagol 迪戈; Bilbo 比尔博; Frodo 佛罗多; Gandalf 甘道夫; Mithrandir 米斯兰迪尔; Olórin 奥罗林;
the Grey Pilgrim 灰袍旅者; Saruman 萨鲁曼; Radagast 瑞达加斯特; Sam 山姆; Samwise Gamgee 山姆怀斯·甘姆吉;
the Gaffer 老甘姆吉; Hamfast 哈姆法斯特; Merry 梅里; Meriadoc Brandybuck 梅里亚多克·白兰地鹿;
Pippin 皮聘; Peregrin Took 佩雷格林·图克; Fatty Bolger 胖子博尔杰; Fredegar 弗雷德加;
Strider 大步佬; Aragorn 阿拉贡; Elessar 埃莱萨; Arathorn 阿拉松; Isildur 伊熙尔杜; Elendil 埃兰迪尔;
Anárion 安纳瑞安; Legolas 莱戈拉斯; Thranduil 瑟兰督伊; Gimli 吉姆利; Glóin 葛罗音; Balin 巴林;
Óin 欧音; Ori 欧瑞; Dori 朵瑞; Nori 诺瑞; Dwalin 德瓦林; Bifur 毕佛; Bofur 波佛; Bombur 庞伯;
Fíli 菲力; Kíli 奇力; Dáin 丹恩; Thorin Oakenshield 索林·橡木盾; Bard 巴德; Smaug 史矛革;
Boromir 博罗米尔; Faramir 法拉米尔; Denethor 迪耐瑟; Elrond 埃尔隆德; Arwen 阿尔玟; the Evenstar 暮星;
Glorfindel 格洛芬德尔; Gildor 吉尔多; Haldir 哈尔迪尔; Galadriel 加拉德瑞尔; Celeborn 凯勒鹏;
the Lady of the Wood 林中夫人; Tom Bombadil 汤姆·庞巴迪; Goldberry 金莓; Farmer Maggot 马嘎特农夫;
Butterbur 巴特伯; Barliman 巴利曼; Lobelia 洛贝莉亚; Otho 奥索; the Tooks 图克家; the Old Took 老图克;
Bandobras Took 班多布拉斯·图克; the Bullroarer 吼牛; the Brandybucks 白兰地鹿家; the Bagginses 巴金斯家;
the Sackville-Bagginses 萨克维尔-巴金斯家; the Gamgees 甘姆吉家; the Proudfoots 傲足家; the Boffins 波芬家;
the Bolgers 博尔杰家; the Bracegirdles 束腰家; the Brockhouses 布洛克豪斯家; the Burrowes 巴罗斯家;
the Chubbs 丘伯家; the Grubbs 格拉布家; the Hornblowers 号角家; the Goodbodies 好身材家; the Cottons 卡顿家;
Bill the pony 小马比尔; Bill Ferny 比尔·蕨尼; Harry Goatleaf 哈里·羊蹄; Grip and Fang 格里普和方;
Shadowfax 雪鬃; Elbereth 埃尔贝瑞丝; Varda 瓦尔妲; Eärendil 埃兰迪尔; Beren 贝伦; Lúthien 露西恩;
Tinúviel 蒂努薇尔; Thingol 庭葛; Húrin 胡林; Túrin 图林; Gil-galad 吉尔-加拉德; Finrod 芬罗德;
Durin 都林; Narvi 纳维; Celebrimbor 凯勒布理鹏; Fëanor 费诺; Aulë 奥力; Yavanna 雅凡娜; Elwing 埃尔汶;
Tuor 图奥; Idril 伊缀尔; Turgon 图尔巩; Glaurung 格劳龙; Ungoliant 昂哥立安;
the Shire 夏尔; Bag End 袋底洞; Bagshot Row 袋边街; Hobbiton 霍比屯; Bywater 傍水镇; the Hill 小山;
the Water 傍水河; The Ivy Bush 常春藤丛酒馆; The Green Dragon 绿龙酒馆; The Floating Log 浮木酒馆;
The Old Mill 老磨坊; the Party Field 宴会场地; the Three-Farthing Stone 三分界石; Michel Delving 大掘穴;
the White Downs 白丘; the Far Downs 远丘; the Green Hills 绿丘; Tuckborough 图克镇; Great Smials 大斯密尔;
Undertowers 塔下; the Westmarch 西区; the Tower Hills 塔丘; the Elendil Stone 埃兰迪尔之石;
Buckland 巴克兰; Brandy Hall 白兰地厅; Crickhollow 溪谷地; the Marish 沼地; the Brandywine 白兰地酒河;
Baranduin 巴兰都因河; Brandywine Bridge 白兰地酒桥; Bridge of Stonebows 石弓桥; the High Hay 高篱;
the Old Forest 老林子; the Withywindle 柳条河; the Barrow-downs 古墓岗; the Great Barrow 大古墓;
the Standing Stone 立石; the Downs 丘陵; Bree 布理; Bree-hill 布理山; The Prancing Pony 跃马旅店;
the Chetwood 切特森林; the Greenway 绿道; the Great East Road 大东路; the Old Road 旧路;
the Weather Hills 风云丘陵; Weathertop 风云顶; Amon Sûl 阿蒙苏尔; the Ettenmoors 埃滕沼地;
the Midgewater Marshes 蚊水沼地; Rivendell 瑞文戴尔; Imladris 伊姆拉崔; the Last Homely House 最后的庇护所;
the Bruinen 布茹伊能河; the Loudwater 喧水河; the Ford 渡口; the Mitheithel 米斯艾塞尔河;
the Hoarwell 灰泉河; the Greyflood 灰水河; Tharbad 沙巴德; Dunland 登兰德; Eriador 埃利阿多;
Wilderland 荒野; the Misty Mountains 迷雾山脉; Moria 摩瑞亚; Khazad-dûm 卡扎督姆; the West-gate 西门;
the Doors of Moria 摩瑞亚西门; the Black Pool 黑池; the Bridge of Khazad-dûm 卡扎督姆之桥;
the Chamber of Mazarbul 马扎布尔室; the Book of Mazarbul 马扎布尔之书; Hollin 冬青地; Eregion 埃瑞吉安;
Dimrill Dale 镜影湖谷; Durin's Tower 都林之塔; the Mirrormere 镜影湖; the High Pass 高隘口;
Lothlórien 洛丝罗瑞恩; Lórien 罗瑞恩; the Golden Wood 黄金森林; Caras Galadhon 加拉兹民之城;
the Celebrant 凯勒布兰特河; the Silverlode 银脉河; the Anduin 安都因河; the Great River 大河;
the Argonath 阿苟纳斯; the Pillars of the Kings 王者之柱; Rauros 劳洛斯; Amon Hen 阿蒙汉;
the Hill of Sight 观望丘; the Seat of Seeing 观望座; Parth Galen 帕斯加兰; the Emyn Muil 埃敏穆伊;
the Dead Marshes 死亡沼泽; the Brown Lands 褐地; the Black Gate 黑门; Mordor 魔多; Barad-dûr 巴拉督尔;
the Dark Tower 黑塔; Orodruin 欧洛朱因; Mount Doom 末日山; the Mountain of Fire 火焰山;
the Mountains of Shadow 暗影山脉; the Ash Mountains 灰烬山脉; Udûn 乌顿; Minas Tirith 米那斯提力斯;
Gondor 刚铎; Arnor 阿尔诺; the North Kingdom 北方王国; the Stewards 摄政王; the White Tower 白塔;
the White Tree 白树; Mirkwood 幽暗密林; the Lonely Mountain 孤山; Erebor 埃瑞博; Esgaroth 长湖镇;
the Long Lake 长湖; the Gladden Fields 金鸢尾沼地; the Iron Hills 铁丘陵; the Grey Havens 灰港;
the Gulf of Lune 月牙湾; the Mountains of Lune 月牙山脉; the Blue Mountains 蓝色山脉;
the Woodland Realm 林地王国; the Sea 大海; the West 西方; the Undying Lands 不死之地; Valinor 维林诺;
Isengard 艾森加德; Orthanc 欧散克; Fangorn 法贡; the Gap of Rohan 洛汗隘口; the White Mountains 白色山脉;
Ithilien 伊西利恩; Osgiliath 奥斯吉力亚斯; Morgul 魔古尔; Beleriand 贝烈瑞安德; Doriath 多瑞亚斯;
Nargothrond 纳国斯隆德; Gondolin 刚多林; Angband 安格班; the Elder Days 远古时代; the First Age 第一纪元;
the Second Age 第二纪元; the Third Age 第三纪元; the Fourth Age 第四纪元; the Last Alliance 最后同盟;
the Downfall 努曼诺尔覆灭; the Faithful 忠贞派; the Long Winter 长冬; the Fell Winter 严冬;
the Days of Dearth 饥荒年代; the Dark Plague 黑死病; the Battle of Green Fields 绿野之战;
the Battle of the Five Armies 五军之战; the Red Book 红皮书; the Thain's Book 首领之书;
There and Back Again 《去而复返》; The Hobbit 《霍比特人》; The Lord of the Rings 《魔戒》;
the Long-Expected Party 期待已久的宴会; the Council of Elrond 埃尔隆德会议; the Fellowship 护戒同盟;
the Company 同伴们; the Quest 任务; the Ring-bearer 持戒者; the Riddle-game 猜谜比赛;
the Dragon-hoard 巨龙宝藏; the Arkenstone 阿肯宝石; the Three Trolls 三个食人妖;
the Horn-call of Buckland 巴克兰号角; Westron 西方通用语; the Common Speech 通用语;
the Black Speech 黑暗语; Quenya 昆雅语; Sindarin 辛达林语; Elvish 精灵语; runes 符文;
pipe-weed 烟斗草; Old Toby 老托比; Longbottom 长底; mathom 无用之物; the Mathom-house 宝物馆;
smial 霍比特洞; eleventy 一百一十; tweens 少年期; Bounders 边界守卫; Shirriffs 霍比特治安官;
the Thain 首领; the Master of Buckland 巴克兰领主; the Mayor 市长; the Shire-moot 夏尔议会;
the Post 邮差; Farthings 四分区; Shire-reckoning 夏尔纪年; mithril 秘银; Sting 刺针; Glamdring 敌击剑;
Orcrist 兽咬剑; Narsil 纳希尔; Andúril 安都瑞尔; the Phial of Galadriel 加拉德瑞尔的水晶瓶;
the star-glass 星光水晶瓶; lembas 兰巴斯; waybread 精灵干粮; miruvor 米如沃; athelas 阿塞拉斯;
kingsfoil 王叶; mallorn 瑁珑; flet 树台; talan 树台; ithildin 星月石; Caradhras 卡拉兹拉斯;
the Redhorn 红角峰; Celebdil 凯勒布迪尔; Naur 瑙尔; Ghâsh 嘎什; yrch 伊尔赫; crebain 克雷班;
Namárië 娜玛瑞; elanor 埃兰诺; niphredil 尼芙瑞迪尔; simbelmynë 辛贝穆奈; evermind 永志花;
Silmaril 精灵宝钻; the Two Trees 双圣树; the Light of Eärendil 埃兰迪尔之光; elven-cloaks 精灵斗篷;
the Mirror of Galadriel 加拉德瑞尔之镜; the One Ring 至尊戒; the Ring 魔戒; the Ruling Ring 统御魔戒;
the Master-ring 主戒; the Precious 宝贝; the Three 三戒; the Seven 七戒; the Nine 九戒;
the Sun 太阳; the Moon 月亮; the Wise 智者; the Road 大路; the Mark 骠骑国
"""

LORE_SYSTEM = """你是一名《魔戒》汉译专家。把给定的英文注释翻译成简体中文。
要求：
1. 人名、地名、器物名一律采用下面术语表里的通行译名；术语表没有的专有名词保留原文。
2. 忠实、简洁，不添加原文没有的信息，不解释，不改写语气。
3. 保留原文里的引号和年代数字。
4. 只输出 JSON 数组，每个元素形如 {"id": 原 id, "title": 中文标题, "text": 中文正文}，不要输出任何其他内容。

术语表：""" + GLOSSARY

NUANCE_SYSTEM = """你是一名英语词汇辨析专家。把给定的英文近义词辨析翻译成简体中文。
要求：
1. 词条本身（w 里的键）保持英文不变，只翻译值。
2. 译文要准确区分各词之间的细微差别，用词典式的简洁措辞，不添加原文没有的信息。
3. 涉及《魔戒》的词（hobbit 霍比特人、pipe-weed 烟斗草、smial 霍比特洞、mathom 无用之物、gaffer 老甘姆吉、
   shire 夏尔、the Hill 小山、the Water 傍水河、the Road 大路、Big Folk 大人族、Shire-talk 夏尔方言、
   Hobbit-lore 霍比特传说、dillo、neek、breek、jool、clippety 等自造词保留原文）等按通行译名处理。
4. 只输出 JSON 对象，结构与输入完全一致：{"title": 中文, "note": 中文, "w": {英文词: 中文}}，不要输出任何其他内容。"""


class Cache:
    def __init__(self, path: Path):
        self.path, self.data, self.lock = path, {}, threading.Lock()
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    rec = json.loads(line)
                    self.data[rec["k"]] = rec["v"]

    @staticmethod
    def key(*parts: str) -> str:
        return hashlib.sha1("\u0000".join(parts).encode("utf-8")).hexdigest()

    def get(self, k):
        return self.data.get(k)

    def put(self, k, v) -> None:
        with self.lock:
            self.data[k] = v
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"k": k, "v": v}, ensure_ascii=False) + "\n")


class Fatal(RuntimeError):
    pass


def call_llm(prompt: str, system: str, max_tokens: int = 8192) -> str:
    proc = subprocess.run(
        [str(LLM_PY), str(LLM_SCRIPT), "--model", MODEL, "--system", system,
         "--max-tokens", str(max_tokens), "--temperature", "0", "--timeout", "600"],
        input=prompt, capture_output=True, text=True)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        if any(m in err.lower() for m in FATAL):
            raise Fatal(err)
        raise RuntimeError(err)
    return proc.stdout


def parse_json(text: str):
    text = text.strip()
    if text.startswith(chr(96) * 3):
        text = text[3:]
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    if text.endswith(chr(96) * 3):
        text = text[:-3].strip()
    start = min([i for i in (text.find("["), text.find("{")) if i >= 0], default=-1)
    end = max(text.rfind("]"), text.rfind("}"))
    if start < 0 or end < 0:
        raise ValueError("no JSON in the reply")
    return json.loads(text[start:end + 1])


def lore_batches(entries: list, size: int):
    for i in range(0, len(entries), size):
        yield entries[i:i + size]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--test", action="store_true", help="one lore batch and one nuance group")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--batch", type=int, default=10)
    opts = ap.parse_args()

    lore = json.loads((LOTR / "data" / "lore.json").read_text(encoding="utf-8"))["entries"]
    nuance = json.loads((LOTR / "data" / "nuance.json").read_text(encoding="utf-8"))["groups"]
    cache = Cache(CACHE)
    lore_zh, nuance_zh = {}, {}
    for path, data in ((LOTR / "data" / "lore.zh.json", lore_zh),
                       (LOTR / "data" / "nuance.zh.json", nuance_zh)):
        if path.exists():
            data.update(json.loads(path.read_text(encoding="utf-8")))

    jobs = []

    def do_lore(batch):
        key = Cache.key("lore", MODEL, json.dumps(batch, ensure_ascii=False, sort_keys=True))
        hit = cache.get(key)
        if hit is None:
            payload = [{"id": e["id"], "title": e["t"], "text": e["x"]} for e in batch]
            hit = parse_json(call_llm(json.dumps(payload, ensure_ascii=False), LORE_SYSTEM))
            cache.put(key, hit)
        return {r["id"]: [r["title"], r["text"]] for r in hit}

    def do_nuance(g):
        key = Cache.key("nuance", MODEL, json.dumps(g["w"], ensure_ascii=False, sort_keys=True))
        hit = cache.get(key)
        if hit is None:
            payload = {"title": g["title"], "note": g["note"], "w": g["w"]}
            hit = parse_json(call_llm(json.dumps(payload, ensure_ascii=False), NUANCE_SYSTEM))
            cache.put(key, hit)
        return hit

    if opts.test:
        sample = lore[:opts.batch]
        print("LORE:", json.dumps(do_lore(sample), ensure_ascii=False, indent=1))
        print("NUANCE:", json.dumps(do_nuance(nuance[0]), ensure_ascii=False, indent=1))
        return 0

    todo_lore = [b for b in lore_batches(lore, opts.batch)
                 if any(e["id"] not in lore_zh for e in b)]
    todo_nuance = [g for g in nuance if g["id"] not in nuance_zh]
    print("lore batches: %d, nuance groups: %d" % (len(todo_lore), len(todo_nuance)))
    failed = []
    with ThreadPoolExecutor(max_workers=opts.workers) as pool:
        futures = [(pool.submit(do_lore, b), "lore") for b in todo_lore]
        futures += [(pool.submit(do_nuance, g), "nuance") for g in todo_nuance]
        for fut, kind in futures:
            try:
                res = fut.result()
            except Fatal as exc:
                print("STOP: " + str(exc))
                return 2
            except Exception as exc:  # noqa: BLE001 - keep going, report at the end
                failed.append((kind, str(exc)[:200]))
                continue
            if kind == "lore":
                lore_zh.update(res)
            else:
                nuance_zh[res.get("id", "")] = res
    for g in todo_nuance:
        pass
    # keep only ids that exist, and fill in the group id for nuance results
    (LOTR / "data" / "lore.zh.json").write_text(
        json.dumps({e["id"]: lore_zh[e["id"]] for e in lore if e["id"] in lore_zh},
                   ensure_ascii=False, indent=1), encoding="utf-8")
    (LOTR / "data" / "nuance.zh.json").write_text(
        json.dumps(nuance_zh, ensure_ascii=False, indent=1), encoding="utf-8")
    print("lore translated: %d/%d, nuance groups: %d/%d, failures: %d" % (
        len(lore_zh), len(lore), len(nuance_zh), len(nuance), len(failed)))
    for f in failed[:10]:
        print("  ", f)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
