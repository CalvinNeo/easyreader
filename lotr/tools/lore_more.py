"""The proper names of the book that had no note, added after an audit.

    python tools/lore_more.py

ENTRIES are new lore notes (English and Chinese); FORMS are further wordings of
notes that already exist ("the Mines" for Moria, "Isildur's Bane" for the Ring).
The script only adds: it never removes a form or changes another note, and it
can be run again after editing the lists below. The pins of the new places are
in tools/places_seed.py.
"""
from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LORE = HERE.parent / "data" / "lore.json"
LORE_ZH = HERE.parent / "data" / "lore.zh.json"

# (id, title, forms, note, (Chinese title, Chinese note))
ENTRIES = [
    ("amonlhaw", "Amon Lhaw", ["Amon Lhaw", "Lhaw"],
     "The Hill of Hearing, on the east bank of the Anduin opposite Amon Hen. A high seat stood on "
     "it in the days of the great kings, and watch was kept there.",
     ("阿蒙劳", "安都因河东岸的听闻丘，与阿蒙汉隔河相对。伟大国王的时代，山上设有高座，有人守望。")),
    ("nenhithoel", "Nen Hithoel", ["Nen Hithoel"],
     "The long lake of the Anduin between the Argonath and the falls of Rauros, fenced in by the "
     "steep grey hills of the Emyn Muil.",
     ("能希索尔", "安都因河上介于阿苟纳斯与劳洛斯瀑布之间的狭长湖泊，四周是埃敏穆伊陡峭的灰色山丘。")),
    ("sarngebir", "Sarn Gebir", ["Sarn Gebir", "the Rapids"],
     "The rapids of the Anduin north of the Argonath, where the river cuts through the hills of "
     "the Emyn Muil. No boat can live in them.",
     ("萨恩格比尔", "阿苟纳斯以北安都因河上的险滩，河水从埃敏穆伊群丘间穿过。船只无法通过。")),
    ("nindalf", "Nindalf", ["Nindalf"],
     "The Wetwang, the wide region of sluggish fen below the falls of Rauros, where the Anduin "
     "becomes tortuous and the Entwash flows in by many mouths.",
     ("宁达尔夫", "又称“湿原”，劳洛斯瀑布下方一片宽阔的缓流沼泽，安都因河在这里变得曲折迂回，恩特河从多条河口汇入。")),
    ("entwash", "The Entwash", ["Entwash"],
     "The river that rises in Fangorn and flows through Rohan to join the Anduin below the falls "
     "of Rauros.",
     ("恩特河", "发源于法贡、流经洛汗，在劳洛斯瀑布下方汇入安都因河的河流。")),
    ("dolguldur", "Dol Guldur", ["Dol Guldur"],
     "The hill in southern Mirkwood where the Necromancer had his stronghold. Gandalf entered it "
     "and found that the Necromancer was Sauron; the White Council drove him out.",
     ("多尔哥多", "幽暗密林南部的一座山丘，死灵法师曾在此据守。甘道夫潜入其中，发现死灵法师正是索隆；白议会后来将他逐出。")),
    ("fornost", "Fornost", ["Fornost", "North Downs"],
     "The chief city of the North Kingdom, on the high North Downs north of Bree. It was the seat "
     "of the kings of Arnor and is now desolate, called Deadmen's Dike.",
     ("佛诺斯特", "北方王国的主要城市，位于布理以北高耸的北丘上。它曾是阿尔诺诸王的都城，如今已成废墟，人称“死人堤”。")),
    ("dale", "Dale", ["Dale"],
     "The city of Men at the foot of the Lonely Mountain, by the head of the Long Lake. It was "
     "destroyed by the dragon Smaug and rebuilt after his death.",
     ("河谷镇", "孤山脚下、长湖顶端的人类城镇。它曾被恶龙史矛革摧毁，恶龙死后得以重建。")),
    ("bucklebury", "Bucklebury", ["Bucklebury", "Bucklebury Ferry", "the Ferry"],
     "The chief village of Buckland, on the east bank of the Brandywine. The Bucklebury Ferry "
     "crosses the river from Buckland to the Marish.",
     ("巴可比", "巴克兰的主要村庄，位于白兰地酒河东岸。巴可比渡口从巴克兰摆渡过河，通往沼地。")),
    ("stock", "Stock", ["Stock", "Golden Perch"],
     "A village of the Eastfarthing, on the road to the Bucklebury Ferry. Its inn, the Golden "
     "Perch, has the best beer in the Eastfarthing.",
     ("斯多克", "东分区的村庄，在通往巴可比渡口的路上。村里的酒馆“金鲈”有东分区最好的啤酒。")),
    ("woodhall", "Woodhall", ["Woodhall"],
     "A village of the Eastfarthing, in the woods between the Yale and the Marish.",
     ("伍德霍尔", "东分区的村庄，位于耶鲁与沼地之间的树林里。")),
    ("archet", "Archet", ["Archet"],
     "A village of the Bree-land, on the edge of the Chetwood east of Bree.",
     ("阿切特", "布理地区的一个村庄，位于布理以东的切特森林边缘。")),
    ("combe", "Combe", ["Combe"],
     "A village of the Bree-land, in a deep valley a little east of Bree.",
     ("库姆", "布理地区的一个村庄，在布理以东不远的一条深谷里。")),
    ("staddle", "Staddle", ["Staddle"],
     "A village of the Bree-land on the south side of Bree-hill, where most of the Bree-hobbits "
     "live.",
     ("斯塔德尔", "布理地区的一个村庄，在布理山南侧，布理的霍比特人大多住在这里。")),
    ("sarnford", "Sarn Ford", ["Sarn Ford"],
     "The ford where the Greenway crosses the Brandywine, at the south-western corner of the "
     "Shire.",
     ("萨恩渡口", "绿道在夏尔西南角渡过白兰地酒河的渡口。")),
    ("woodyend", "Woody End", ["Woody End"],
     "A wild corner of the Eastfarthing, between the Green Hills and the Brandywine.",
     ("伍迪恩德", "东分区的一处荒野角落，在绿丘与白兰地酒河之间。")),
    ("haysend", "Haysend", ["Haysend"],
     "The place where the Withywindle flows out of the Old Forest into the Brandywine. The High "
     "Hay ends here.",
     ("海森德", "柳条河从老林子流入白兰地酒河的地方。高篱也在这里到头。")),
    ("cerinamroth", "Cerin Amroth", ["Cerin Amroth"],
     "The hill in the heart of Lórien where the mound of Amroth stands. The Company rests there "
     "and feels the power of the Lady of the Galadhrim.",
     ("凯林安洛斯", "洛丝罗瑞恩腹地的一座山丘，安洛斯的坟丘就在这里。同伴们曾在此歇息，并感到加拉兹民那位夫人的力量。")),
    ("naith", "The Naith", ["Naith"],
     "The Gore, the land that lies like a spearhead between the Celebrant and the Anduin in "
     "Lórien. Few strangers are permitted to set foot there.",
     ("奈斯", "又称“楔形地”，洛丝罗瑞恩境内夹在凯勒布兰特河与安都因河之间、形如矛尖的土地。很少有外人获准踏入。")),
    ("nimrodel", "Nimrodel", ["Nimrodel"],
     "The stream that runs through Lórien to the Celebrant, named for the Elf-maiden Nimrodel, "
     "whose song the Elves still sing. Its bridge is broken down.",
     ("宁洛德尔", "流经洛丝罗瑞恩、汇入凯勒布兰特河的小溪，因精灵少女宁洛德尔而得名，精灵至今仍传唱她的歌。溪上的桥已经断了。")),
    ("sirannon", "Sirannon", ["Sirannon"],
     "The Gate-stream, which ran out from the cliffs near the West-gate of Moria. Its water has "
     "been dammed into a dark pool before the gate.",
     ("西拉农", "“门溪”，从摩瑞亚西门附近崖脚流出的溪流。它的水被堵成了门前的一汪黑潭。")),
    ("belfalas", "Belfalas", ["Belfalas"],
     "The great bay of the south into which the Anduin flows, and the coast of Gondor around it.",
     ("贝尔法拉斯", "南方的大海湾，安都因河在此入海；也指海湾一带的刚铎海岸。")),
    ("forestriver", "Forest River", ["Forest River"],
     "The swift river that runs through northern Mirkwood, the river of the Woodland Realm of "
     "the Elves.",
     ("森林河", "流经幽暗密林北部的湍急河流，是精灵林地王国的河。")),
    ("nomanlands", "Noman-lands", ["Noman-lands"],
     "The bleak, empty country between the Dead Marshes and Cirith Gorgor, across which the "
     "armies of the Last Alliance marched.",
     ("无人之地", "死亡沼泽与西力斯戈哥之间荒凉空旷的地带，最后同盟的大军曾由此行进。")),
    ("eldamar", "Eldamar", ["Eldamar", "Valimar", "Ilmarin", "Mount Everwhite"],
     "Eldamar is the land of the Elves in the Undying Lands, where the city of Tirion stands. "
     "Valimar is the city of the Valar, and Ilmarin, on Mount Everwhite, is the house of Varda.",
     ("艾尔达玛", "艾尔达玛是“不死之地”里精灵的国土，提理安城就在那里。瓦利玛是维拉的城市；伊尔玛林是瓦尔达在永白峰上的宫殿。")),
    ("reunitedkingdom", "Reunited Kingdom", ["Reunited Kingdom"],
     "The North and South Kingdoms joined again under one king, Aragorn Elessar, after the War "
     "of the Ring. The Shire was included in it.",
     ("联合王国", "魔戒大战之后，北方王国与南方王国在阿拉贡·埃莱萨王治下重新合为一国，夏尔也在其中。")),
    ("amroth", "Amroth", ["Amroth"],
     "The Elven king who ruled Lórien before Celeborn. He was lost at sea, and the Elves sing of "
     "him in the song of Nimrodel.",
     ("安洛斯", "在凯勒鹏之前统治洛丝罗瑞恩的精灵王。他葬身大海，精灵在《宁洛德尔之歌》里传唱他。")),
    ("gwaihir", "Gwaihir", ["Gwaihir", "Eagles of the Mountains"],
     "Gwaihir the Windlord, the Lord of the Eagles, who carried Gandalf away from the tower of "
     "Orthanc.",
     ("关赫", "风王关赫，巨鹰之王，曾把甘道夫从欧散克塔上带走。")),
    ("thror", "Thrór", ["Thrór"],
     "The dwarf king, grandfather of Thorin Oakenshield, who was killed in Moria. The last of "
     "the Seven rings was his.",
     ("索尔", "矮人国王、索林·橡木盾的祖父，死于摩瑞亚。七戒中的最后一枚曾属于他。")),
    ("thrain", "Thráin", ["Thráin"],
     "The dwarf king, father of Thorin Oakenshield. The One Ring was taken from him by torment "
     "in the dungeons of Dol Guldur.",
     ("索莱因", "矮人国王、索林·橡木盾的父亲。至尊戒是在多尔哥多的地牢里被折磨着夺走的。")),
    ("cirdan", "Círdan", ["Círdan"],
     "Círdan the Shipwright, the master of the Grey Havens and one of the oldest of the Elves.",
     ("奇尔丹", "造船者奇尔丹，灰港的主人，是最年长的精灵之一。")),
    ("galdor", "Galdor", ["Galdor"],
     "An Elf of the Grey Havens, sent by Círdan to the Council of Elrond.",
     ("加尔多", "灰港的精灵，受奇尔丹差遣前来参加埃尔隆德会议。")),
    ("erestor", "Erestor", ["Erestor"],
     "The chief of the counsellors of Elrond's household at Rivendell.",
     ("埃瑞斯托", "瑞文戴尔埃尔隆德家中众顾问之首。")),
    ("lindir", "Lindir", ["Lindir"],
     "An Elf of Rivendell, who hears Bilbo sing his song of Eärendil.",
     ("林迪尔", "瑞文戴尔的精灵，聆听了比尔博演唱的埃兰迪尔之歌。")),
    ("elladan", "Elladan and Elrohir", ["Elladan", "Elrohir"],
     "The sons of Elrond, twin brothers of Arwen, who ride far afield with the Rangers of the "
     "North.",
     ("埃拉丹与埃洛希尔", "埃尔隆德的两个儿子、阿尔玟的孪生兄弟，常与北方游侠一同远行。")),
    ("rumil", "Rúmil and Orophin", ["Rúmil", "Orophin"],
     "Brothers of Haldir, Elves of Lórien who guard the borders of the Golden Wood.",
     ("儒米尔与欧洛芬", "哈尔迪尔的兄弟，守卫黄金森林边境的洛丝罗瑞恩精灵。")),
    ("drogo", "Drogo Baggins", ["Drogo"],
     "Frodo's father, a Baggins who married Primula Brandybuck. He and his wife were drowned in "
     "a boating accident on the Brandywine.",
     ("德罗哥·巴金斯", "佛罗多的父亲，娶了普莉缪拉·白兰地鹿。他和妻子在白兰地酒河上划船时双双溺亡。")),
    ("tedsandyman", "Ted Sandyman", ["Ted Sandyman", "Sandyman", "Ted"],
     "The son of the Hobbiton miller, who joins in the talk about Mr. Bilbo at the Green Dragon.",
     ("泰德·桑迪曼", "霍比屯磨坊主的儿子，在绿龙酒馆里跟着众人议论比尔博先生。")),
    ("bob", "Bob", ["Bob"],
     "A hobbit who works at the Prancing Pony in Bree and looks after the stables.",
     ("鲍勃", "在布理跃马旅店干活、照看马厩的霍比特人。")),
    ("nob", "Nob", ["Nob"],
     "A hobbit who works at the Prancing Pony in Bree.",
     ("诺勃", "在布理跃马旅店干活的霍比特人。")),
    ("underhill", "Mr. Underhill", ["Underhill"],
     "The travelling name that Gandalf gives Frodo, so that the name of Baggins is not spoken "
     "outside the Shire.",
     ("昂德希尔", "甘道夫给佛罗多起的出行化名，为的是不在夏尔之外提起巴金斯这个姓氏。")),
    ("folco", "Folco Boffin", ["Folco"],
     "A hobbit of the Boffin family, a friend of Bilbo and Frodo, who helps with the packing of "
     "Bag End.",
     ("弗尔科·波芬", "波芬家的霍比特人，比尔博和佛罗多的朋友，曾帮着收拾袋底洞。")),
    ("gorbadoc", "Gorbadoc Brandybuck", ["Gorbadoc"],
     "The old Master of Buckland, father-in-law of Drogo Baggins and grandfather of Merry. He "
     "kept a generous table at Brandy Hall.",
     ("戈巴多克·白兰地鹿", "巴克兰的老主人，德罗哥·巴金斯的岳父、梅里的祖父。他在白兰地厅里总是好酒好菜款待客人。")),
    ("rory", "Rory Brandybuck", ["Rory"],
     "An old Brandybuck who doubted that Bilbo's disappearance was a prank.",
     ("罗里·白兰地鹿", "一位年长的白兰地鹿，他不相信比尔博的失踪只是一场恶作剧。")),
    ("twofoot", "Daddy Twofoot", ["Daddy Twofoot"],
     "The Gaffer's next-door neighbour in Hobbiton.",
     ("两脚老爹", "霍比屯里老甘姆吉的隔壁邻居。")),
    ("gorhendad", "Gorhendad Oldbuck", ["Gorhendad Oldbuck", "Gorhendad"],
     "The head of the Oldbuck family, who crossed the Brandywine and settled in Buckland. His "
     "descendants took the name Brandybuck.",
     ("戈亨达德·老雄鹿", "老雄鹿家族的族长，后来渡过白兰地酒河，定居巴克兰。他的后代改姓白兰地鹿。")),
    ("hal", "Hal", ["Hal"],
     "A cousin of the Gaffer's who works for Mr. Boffin at Overhill and goes hunting in the "
     "Northfarthing.",
     ("哈尔", "老甘姆吉的堂兄弟，在奥弗希尔给波芬先生干活，常去北分区打猎。")),
    ("barley", "Barley", ["Barley"],
     "A hobbit of Bree, one of the company at the Prancing Pony.",
     ("巴利", "布理的霍比特人，跃马旅店里的酒客之一。")),
    ("breefolk", "Bree-land names",
     ["Mugwort", "Rushlight", "Goatleaf", "Heather-toes", "Appledore", "Thistlewool"],
     "The Men and Hobbits of Bree are named after plants and trees, which the Shire-folk find "
     "odd: Rushlight, Goatleaf, Heather-toes, Appledore, Thistlewool, Ferny, Butterbur and "
     "Mugwort are all Bree-landers.",
     ("布理人的姓氏", "布理的人类和霍比特人以草木为姓，夏尔人觉得古怪：Rushlight、Goatleaf、Heather-toes、Appledore、Thistlewool、Ferny、Butterbur、Mugwort 都是布理人。")),
    ("valandil", "Valandil", ["Valandil"],
     "The son and heir of Isildur, who was a child when his father was killed. The shards of "
     "Narsil were brought to him in Rivendell, and he became the first king of Arnor.",
     ("瓦兰迪尔", "伊熙尔杜的儿子和继承人，父亲被杀时他还是个孩子。埃兰迪尔之剑的碎片被送到瑞文戴尔交给他，他后来成为阿尔诺的第一位国王。")),
    ("barahir", "Barahir", ["Barahir"],
     "The Steward of Gondor who wrote down the tale of Aragorn and Arwen. He was a grandson of "
     "Faramir.",
     ("巴拉希尔", "写下阿拉贡与阿尔玟故事的那位刚铎摄政王，是法拉米尔的孙子。")),
    ("barahir_beren", "Barahir, father of Beren", ["son of Barahir"],
     "The father of Beren, a mortal man. His story is told in the song of Beren and Lúthien.",
     ("巴拉希尔（贝伦之父）", "贝伦的父亲，是一位凡人。他的故事见于《贝伦与露西恩之歌》。")),
    ("argeleb", "Argeleb II", ["Argeleb II"],
     "The high king at Fornost who granted the hobbits the land between the Brandywine and the "
     "Far Downs. He was the twentieth king of the Northern line of Arnor.",
     ("阿盖勒布二世", "准许霍比特人迁入白兰地酒河与远丘之间土地的那位佛诺斯特至高王，是阿尔诺北方王系第二十位国王。")),
    ("outsiders", "Outsiders", ["Outsiders"],
     "The Shire-hobbits' name for the people of Bree and for anyone else who lives beyond the "
     "borders of the Shire.",
     ("外人", "夏尔的霍比特人对布理人以及其他住在边界之外的人的称呼。")),
    ("lithe", "The Lithe", ["Midsummer", "the Lithe"],
     "Midsummer, the hobbits' midsummer festival. The Free Fair is held on the White Downs at "
     "the Lithe, and the Mayor is elected there every seven years.",
     ("仲夏节", "霍比特人的仲夏节。自由集市在白丘的仲夏节上举行，市长每七年在那里选举一次。")),
    ("dora", "Dora Baggins", ["DORA BAGGINS", "Dora Baggins"],
     "Drogo's sister, an aunt of Frodo. Bilbo gave her a large waste-paper basket in memory of a "
     "long correspondence.",
     ("朵拉·巴金斯", "德罗哥的妹妹，佛罗多的姑母。比尔博送给她一只大废纸篓，纪念两人长期的通信。")),
    ("hugo", "Hugo Bracegirdle", ["HUGO BRACEGIRDLE", "Hugo Bracegirdle"],
     "A hobbit who was a great borrower of books. Bilbo gave him an empty book-case.",
     ("雨果·布雷斯格德尔", "一个酷爱借书的霍比特人。比尔博送了他一个空书柜。")),
    ("whitecouncil", "The White Council", ["the White Council", "White Council"],
     "The council of the Wise, of which Gandalf and Saruman were members. It drove the "
     "Necromancer out of Dol Guldur in the year that Bilbo found the Ring.",
     ("白议会", "由智者组成的议会，甘道夫和萨鲁曼都是成员。正是在比尔博找到魔戒的那一年，白议会把死灵法师逐出了多尔哥多。")),
]

# further wordings of notes that already exist: id -> forms
FORMS = {
    "amonhen": ["Hen"],
    "arnor": ["Kingdom"],
    "balrog": ["Durin\u2019s Bane"],
    "bigfolk": ["Big People", "Big"],
    "bill": ["Fatty Lumpkin", "Lumpkin"],
    "billferny": ["Ferny"],
    "blackgate": ["Cirith Gorgor"],
    "council": ["Council"],
    "brandybuck": ["Brandy-buck"],
    "brandywinebridge": ["the Great Bridge", "the Bridge"],
    "dimrill": ["Dimrill Stair", "Dimrill Gate"],
    "dunedain": ["Dúnadan"],
    "enemy": ["Enemy"],
    "elbereth": ["Gilthoniel"],
    "fellowship": ["Ring\u2019s Company", "Company"],
    "ford": ["Ford"],
    "frodo": ["FRODO BAGGINS"],
    "gildor": ["Inglorion"],
    "greatbarrow": ["the Barrow"],
    "greyhavens": ["the Havens"],
    "gwaihir": ["Great Eagles", "Eagles of the Misty Mountains", "Eagles"],
    "minastirith": ["Minas Anor", "Tower of the Setting Sun", "Tower of Guard"],
    "mirrormere": ["Mirror mere"],
    "mitheithel": ["River Hoarwell", "the Last Bridge"],
    "moon": ["Moon"],
    "morgoth": ["the Great Enemy"],
    "morgul": ["Minas Ithil", "Tower of the Rising Moon", "Tower of Sorcery"],
    "moria": ["the Mines", "Mines"],
    "nine": ["Nine"],
    "numenor": ["Westernesse"],
    "oin": ["Ó in"],
    "oldforest": ["the Forest", "Forest"],
    "ring": ["Isildur\u2019s Bane"],
    "sackville": ["SACKVILLE-BAGGINS", "S.-B."],
    "sea": ["Sea", "Sundering Seas"],
    "sun": ["Sun", "Anor"],
    "tom": ["Iarwain", "Iarwain Ben-adar", "Tom Bombadillo", "Bombadillo"],
}


def main() -> int:
    data = json.loads(LORE.read_text(encoding="utf-8"))
    by_id = {e["id"]: e for e in data["entries"]}
    added = 0
    for eid, title, forms, note, _zh in ENTRIES:
        entry = by_id.get(eid)
        if entry is None:
            entry = {"id": eid, "t": title, "m": [], "x": note}
            data["entries"].append(entry)
            by_id[eid] = entry
            added += 1
        entry["t"], entry["x"] = title, note
        for form in forms:
            if form not in entry["m"]:
                entry["m"].append(form)
    extended = 0
    for eid, forms in FORMS.items():
        assert eid in by_id, eid
        for form in forms:
            if form not in by_id[eid]["m"]:
                by_id[eid]["m"].append(form)
                extended += 1
    LORE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    zh = json.loads(LORE_ZH.read_text(encoding="utf-8"))
    for eid, _title, _forms, _note, pair in ENTRIES:
        zh[eid] = [pair[0], pair[1]]
    LORE_ZH.write_text(json.dumps(zh, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    print("notes: %d in the list, %d new; forms added to old notes: %d; notes in all: %d" % (
        len(ENTRIES), added, extended, len(data["entries"])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
