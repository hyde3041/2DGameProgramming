"""Draw equipment heraldry and the paired tactical skill in the HUD's native 32px grid."""

from build_caster_skill_icons import build_icons, IVORY


def bolt(d, x, y, length, shadow, edge):
    d.line((x, y, x+length, y-length), fill=shadow, width=3)
    d.line((x, y-1, x+length, y-length-1), fill=edge)
    d.polygon(((x+length-4,y-length),(x+length+2,y-length-2),(x+length,y-length+3)),
              fill=edge, outline=shadow)


def pinecone(d, slot, shade, base, light):
    if slot == 1:
        for x, y in ((8,22),(13,21),(17,23)):
            bolt(d, x, y, 9, base, light)
    else:
        for x, y in ((7,18),(12,15),(17,18)):
            bolt(d, x,y,7,base,light)
        d.polygon(((5,21),(13,18),(12,22),(17,20),(13,26),(7,26)),fill=base,outline=shade)
        d.line((7,24,11,20),fill=IVORY,width=2)


def april(d, slot, shade, base, light):
    if slot == 1:
        d.arc((5,5,23,27),250,86,fill=base,width=3)
        d.line((13,5,13,24),fill=light)
        bolt(d,10,20,10,base,IVORY)
    else:
        d.polygon(((5,24),(8,16),(12,10),(13,5),(16,10),(22,6),(21,12),
                   (26,17),(22,21),(20,26),(14,22)),fill=shade,outline=base)
        d.line([(11,17),(15,15),(20,16)],fill=light,width=2)
        d.line([(19,22),(22,21),(25,18)],fill=base)
        d.line((5,23,10,20),fill=IVORY)


def turret(d, x,y,shade,base,light):
    d.line((x-2,y+2,x-5,y+7),fill=shade,width=3)
    d.line((x+1,y+2,x+5,y+7),fill=base,width=2)
    d.polygon(((x-4,y-3),(x+2,y-4),(x+6,y-2),(x+1,y+2),(x-4,y+1)),fill=base,outline=light)
    d.line((x+1,y-2,x+7,y-5),fill=light,width=2)


def pozemka(d,slot,shade,base,light):
    if slot==1:
        turret(d,15,16,shade,base,light)
        d.line([(8,12),(6,15),(12,17)],fill=base,width=2)
    else:
        turret(d,10,20,shade,base,light)
        bolt(d,12,14,8,base,IVORY)
        bolt(d,16,17,8,base,light)
        bolt(d,20,20,6,shade,base)


def fiammetta(d,slot,shade,base,light):
    if slot==1:
        d.polygon(((6,22),(10,17),(13,17),(11,14),(19,7),(24,6),(25,12),
                   (17,19),(14,18),(14,22),(10,25)),fill=base,outline=shade)
        d.line((13,16,21,8),fill=light,width=2)
    else:
        d.ellipse((5,17,26,26),outline=base,width=2)
        d.polygon(((11,21),(9,16),(13,17),(13,10),(16,12),(21,5),(20,14),
                   (24,13),(21,19),(17,22)),fill=base,outline=shade)
        d.polygon(((13,20),(16,17),(17,13),(19,17),(17,21)),fill=light)


def crescent(d,x,y,r,shade,base,light):
    d.polygon([(x-r,y),(x-r+2,y-r+1),(x+2,y-r),(x,y-r+3),(x-r+3,y-1),
               (x-r+4,y+2),(x+2,y+r-1),(x-3,y+r-1)],fill=base,outline=shade)
    d.line([(x-r+1,y-1),(x-r+2,y-r+2),(x,y-r+1)],fill=light)


def precis(d,slot,shade,base,light):
    if slot==1:
        crescent(d,17,15,9,shade,base,light)
        d.polygon(((18,12),(22,16),(18,20),(15,16)),fill=light)
    else:
        d.arc((6,6,25,26),208,347,fill=shade)
        d.arc((6,6,25,26),32,151,fill=base)
        for x,y in ((15,10),(10,20),(24,19)):
            crescent(d,x,y,5,shade,base,light)


def wall(d,x,y,h,shade,base,light):
    d.polygon(((x,y),(x-3,y-2),(x-3,y-h+2),(x+1,y-h),(x+4,y-h+1),
               (x+4,y-2)),fill=base,outline=shade)
    d.line([(x-2,y-h+3),(x+1,y-h+2),(x+1,y-3)],fill=light)


def rosmontis(d,slot,shade,base,light):
    if slot==1:
        wall(d,15,24,17,shade,base,light)
        d.line([(6,19),(9,15),(9,11)],fill=base,width=2)
        d.line([(21,22),(24,18),(24,15)],fill=light)
    else:
        d.ellipse((5,20,27,26),outline=base)
        wall(d,11,24,14,shade,base,light)
        wall(d,20,20,15,shade,base,light)


def typhon(d,slot,shade,base,light):
    if slot==1:
        d.arc((3,6,22,27),226,54,fill=base,width=3)
        d.line((9,7,21,23),fill=light)
        bolt(d,8,22,13,base,IVORY)
    else:
        d.arc((6,8,25,26),20,173,fill=base,width=2)
        d.arc((6,8,25,26),198,340,fill=base,width=2)
        for x,y in ((12,15),(16,19),(21,16)):
            d.line((x+1,y-9,x,y+2),fill=light,width=2)
            d.polygon(((x-2,y),(x+2,y),(x,y+4)),fill=IVORY)


SNIPERS = [
    ("45-pinecone","overpressure-burst",pinecone,("#895b42","#e0a062","#ffdf97")),
    ("46-april","flexible-camouflage",april,("#724b6b","#c07c9b","#ffcadb")),
    ("47-pozemka","crossfire-burst",pozemka,("#894a5b","#d7828b","#ffddc2")),
    ("48-fiammetta","fixed-barrage",fiammetta,("#913f38","#f47d44","#ffe791")),
    ("49-precis","crescent-orbit",precis,("#4d527a","#a5a8e5","#e2fff6")),
    ("50-rosmontis","tactical-walls",rosmontis,("#485e73","#75abbb","#ddf0e6")),
    ("51-typhon","hunting-mark",typhon,("#635278","#bd9bc4","#ffdeb7")),
]


if __name__ == "__main__":
    build_icons(SNIPERS, first_skill_ids={"45-pinecone":"nail-burst","47-pozemka":"typewriter"})
