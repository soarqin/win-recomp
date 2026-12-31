"""Fresh menu loads, manual saves, controls and serialized boundary cases."""
import struct

from common import replay
from games.rich4.tests.smoke import digest

MAPS = (
    ("taiwan", 89871, "0AA58C85 BE1DBCDC E1F8C84C 86D1EC20 316BB2EC E77EFDCA"),
    ("china", 106131, "E8F6C522 C86361E0 A8A4CC67 50B0E60A D1702D71 01B4ED45"),
    ("japan", 91371, "47306D1C B0B11C89 39342581 E1A7279D B972ADE4 38CD918D"),
    ("usa", 95371, "F5083FA3 D55AEA80 43D773F2 B512095E 32790A87 7D56176F"),
    ("star", 93111, "08C2C60B A98F95B6 C94BD576 3F465409 870D5DE6 DD3964A7"),
    ("ancient", 118011, "ED1743DC 88AF5895 58030E0D 84DEC1BF 2C4D8D18 3E4F98AF"),
    ("dinosaur", 117951, "178BEF0C AC771958 55543319 AD55A7C2 A0964100 F1AB0DF8"),
    ("island", 90111, "D9F08D80 31E5B560 8236692D 8A5266A4 5C14BDF3 F0E73521"),
)
TOOLS = (
    (20, "help", "4282EE98", "3FBCEBA4"), (60, "system", "D4D42384", "96B7C7CE"),
    (100, "ai", "A3631106", "B7E6393D"), (220, "atlas", "F162EFD3", "7A220779"),
    (260, "assets", "66EF99FD", "8EFD5FE1"), (300, "items", "C9C0A901", "8B9E0AA4"),
    (340, "cards", "04052A38", "A6E51EAD"), (380, "auction", "CD5F2498", "F3A1B13A"),
    (420, "exchange", "B9233720", "E5B8690A"),
)
TURN = [(55, 224, 152), (420, "shot first"), (440, 194, 318), (530, 194, 318),
        (680, 194, 318), (815, 194, 318), (925, "shot later")]


def change(suite, save, size, offset, before, after):
    data = bytearray(save.read_bytes())
    if len(data) != size or len(before) != len(after) or data[offset:offset+len(before)] != before:
        raise ValueError(f"Unexpected record {save} at {offset:#x}")
    data[offset:offset+len(before)] = after
    result = replay.directory(suite.work, "prepared-") / save.name
    result.write_bytes(data)
    return result


def maps(suite):
    for i, (name, size, hashes) in enumerate(MAPS):
        mode, row = divmod(i, 4)
        board, saved, start, roll, first, later = hashes.split()
        data = suite.run("new-"+name, [(5, 68 if mode else 188, 378), (12, 599, (44,77,113,144)[row]),
                                      (18, 325, 115), (26, 493, 190), (295, "down 27"), (296, "up 27"),
                                      (400, "down 27"), (401, "up 27"), (500, "shot board"),
                                      (525, 182, 18), (540, 212, 70), (575, "shot saved"), (580, "end")],
                         {"board": board, "saved": saved}, ["read MAP.MKF ok", "[file] 541 write SAVE1.DAT ok"])
        path = data / "SAVE1.DAT"
        blob = path.read_bytes()
        if len(blob) != size or struct.unpack_from("<HHI", blob, 8) != (row, mode, 4):
            raise AssertionError(f"Wrong scenario {name} in {path}")
        print(f"Map {name} {digest(path)}", flush=True)
        suite.run("resume-"+name, [*load(1), (50, "shot start"), (55, 224, 152), (225, "shot roll"),
                                   *TURN[1:], (975, "end")],
                  {"start": start, "roll": roll, "first": first, "later": later}, loaded(1), [path])
        if name in ("japan", "star"):
            done = "F31A9239" if name == "japan" else "AB4D965F"
            suite.run("round-"+name, [*load(1), *TURN, *((t, 194, 318) for t in range(1100, 3000, 300)),
                                      (3220, "shot done"), (3250, "end")],
                      {"first": first, "later": later, "done": done},
                      [*loaded(1), "write SAVE0.DAT ok"], [path])


def load(slot):
    return [(5, 334, 378), (14, 232, 60 + 71*slot)]


def loaded(slot):
    return [f"[file] 15 read SAVE{slot}.DAT ok", "[file] 15 read MAP.MKF ok", "handler 417e26"]


def panels(suite, save):
    for x, name, panel, back in TOOLS:
        suite.run(name, [*load(0), (50, x, 19), (85, "shot panel"), (100, "right"), (135, "shot back"), (150, "end")],
                  {"panel": panel, "back": back}, loaded(0), [save])
    for name, x, px, py, select, after in (
        ("roadblock", 300, 116, 169, "62C2964F", "EE1A6C0C"),
        ("robot", 300, 187, 160, "AABD3606", "C3F627EF"),
        ("card", 340, 119, 159, "040B07C0", "64236589"),
        ("target", 340, 191, 157, "7EC51443", "D332872E"),
        ("ghost", 340, 334, 163, "8EF4F088", "783DA42B"),
        ("stock", 420, 134, 40, "3AB9244C", "3950CB9A"),
    ):
        suite.run(name, [*load(0), (50, x, 19), (78, px, py), (138, "shot select"),
                         (172, "right"), (210, "shot next"), (260, "end")],
                  {"select": select, "next": after}, loaded(0), [save])


def calendar(suite, tomorrow):
    rows = ((10, "5F36B5F2", "77C89E7B", (1, 11, 2002)), (12, "1ACC28A7", "F06098FE", (1, 1, 2003)))
    for month, report, later, expected in rows:
        path = change(suite, tomorrow, 95371, 4, bytes((24,10,210,7)), bytes((31,month,210,7)))
        data = suite.run(f"month-{month}", [*load(0), (55, 224, 152), (420, 196, 314), (670, "shot report"),
                                           *((t, 220, 286) for t in (710, 920, 1120, 1320, 1530, 1740)),
                                           (1920, "shot later"), (1980, "end")],
                         {"report": report, "later": later},
                         [*loaded(0), "handler 437e61", "write SAVE0.DAT ok"], [path], prepared=True)
        result = (data / "SAVE0.DAT").read_bytes()
        if (len(result) != 95371 or struct.unpack_from("<BBH", result, 4) != expected or
                struct.unpack_from("<II", result, 0x94) != (258273, 3307643)):
            raise AssertionError(f"Wrong monthly statement {data}")


def cash_threshold(suite, saved):
    for cash, start, price, late in ((5999, "6C9BB3EE", "F786FD2D", "D99CC7A6"),
                                    (6000, "496E9D1F", "1BE1D829", "3125B2E0"),
                                    (6001, "5145D464", "0D37D796", "7DFB46EC")):
        path = change(suite, saved, 90111, 44, struct.pack("<I", 150000), struct.pack("<I", cash))
        path = path.rename(path.with_name("SAVE1.DAT"))
        data = suite.run(f"cash-{cash}", [*load(1), (50, "shot start"), (55, 224, 152), (450, "shot price"),
                                         (465, 194, 317), *((t, 194, 318) for t in (1000,1300,1600,1900,2300,2600)),
                                         (3000, "shot late"), (3020, "end")],
                         {"start": start, "price": price, "late": late},
                         [*loaded(1), "write SAVE0.DAT ok", "[msg] 467 402 0 1 handler 45367e"
                          if cash >= 6000 else "[msg] 467 202 0 13d00c2 handler 417e26"], [path], prepared=True)
        record = (data / "SAVE0.DAT").read_bytes()
        if (len(record) != 90111 or record[4:8] != bytes((18,9,210,7)) or
                struct.unpack_from("<II", record, 44) != (cash-6000 if cash >= 6000 else cash, 150000)):
            raise AssertionError(f"Wrong purchase {data}")


def goals(suite):
    prefix = [(5, 188, 378), (27, 325, 115), (35, 493, 190), (305, "down 27"), (306, "up 27"),
              (410, "down 27"), (411, "up 27"), (500, "shot board"), (525, 182, 18),
              (540, 212, 70), (575, "shot saved"), (580, "end")]
    records = []
    for name, menu, choice in (("control", 0, 0), ("limit", 382, 357), ("goal", 415, 396)):
        actions = prefix.copy()
        if menu:
            actions[1:1] = [(13, 612 if name == "limit" else 613, menu), (18, 572 if name == "limit" else 570, choice)]
        data = suite.run(name, actions, {"board": "BD9ED80C", "saved": "BE1DBCDC"}, ["write SAVE1.DAT ok"])
        saved = data / "SAVE1.DAT"
        records.append(saved.read_bytes())
    control, limit, goal = records
    if len(control) != 89871 or control[0x2682:0x268a] != bytes(8):
        raise AssertionError("Unexpected Taiwan record")
    for result, offset, value in ((limit, 0x2682, 30), (goal, 0x2686, 600000)):
        if result != control[:offset] + struct.pack("<I", value) + control[offset+4:]:
            raise AssertionError("Unexpected goal settings")
    for name, player, old, new, first, result, done, handler in (
        ("winner", 0, 100000, 600000, "316BB2EC", "C1506C21", "E601835B", "4060e9"),
        ("loser", 1, 120000, 610000, "6850B749", "7AFE9459", "7AFE9459", "40363a"),
    ):
        path = change(suite, saved, 89871, 44+104*player, struct.pack("<I", old), struct.pack("<I", new))
        suite.run(name, [*load(1), *TURN, *((t, 194, 318) for t in (1100,1400,1700,2000)),
                         (2300, "shot result"), (3000, "shot done"), (3070, "end")],
                  {"first": first, "later": "E77EFDCA", "result": result, "done": done},
                  [*loaded(1), "write SAVE0.DAT ok", f"handler {handler}"], [path], prepared=True)


CARDS = (
    ("F0D41B03", "370EB279"),
    ("5A20119E", "2A4E00F6"),
    ("432F9F25", "222207ED"),
    ("3D900F5F", "2A4E00F6"),
    ("2D8CA3DE", "2A4E00F6"),
    ("B7C29193", "7D3FF489"),
    ("816CF22B", "897440BA"),
    ("8B148302", "0958E193"),
    ("B5DF2195", "2A4E00F6"),
    ("7C2F4DF0", "2A4E00F6"),
    ("F93EDF0A", "2A4E00F6"),
    ("A85E023D", "2A4E00F6"),
    ("1DF8BF0F", "2A4E00F6"),
    ("B5A2C87B", "AAC3A9DA"),
    ("9AB174C6", "370EB279"),
    ("5E0A08F0", "2A4E00F6"),
    ("9E289B63", "2A4E00F6"),
    ("BD5056FF", "71998438"),
    ("840E5EED", "375FFD52"),
    ("CEDEC78E", "D560A74C"),
    ("6A411840", "3E0D2D5B"),
    ("E7FED4A9", "992A094D"),
    ("E31363DC", "A1A37725"),
    ("F0C8308A", "7D95C759"),
    ("DD5489AF", "7D95C759"),
    ("87150336", "2A4E00F6"),
    ("423EEB2B", "2A4E00F6"),
    ("F64780F4", "2A4E00F6"),
    ("D481A8FF", "2A4E00F6"),
    ("AEB51CC8", "A95C8658"),
)
ITEMS = (
    ("F478265C", "F1788612"),
    ("55B24F99", "2A4E00F6"),
    ("1CCAEE12", "2A4E00F6"),
    ("D83E3A2A", "2A4E00F6"),
    ("2CA2BB27", "7E8EC080"),
    ("CE06EAF3", "8B51B9B8"),
    ("039907B9", "1BCA87AC"),
    ("DD1ACA78", "528CC216"),
    ("69FEBF36", "2A4E00F6"),
    ("B9900295", "AEF62F3D"),
    ("63E0AD39", "2A4E00F6"),
    ("B736C8B9", "98F6D218"),
    ("636C1728", "78D6A71E"),
)
STOPS = {
    106: "23A42A49 179929ED 135A36E9",
    109: "AD1519B2 C9515C87 665ADF4E",
    112: "398CFC43 3875A93B DC59E1B2",
    13: "F8AE944D C31F18CD 6BF6735A",
    19: "C0CB7745 17451219 19E94336",
    24: "439DCFE3 D4F1750C D4F1750C",
    27: "74D84667 2A9AC8AF 35DA9046",
    40: "A383C92D 37A785BE 8C8E470B",
    52: "B45AA14D AFB61E58 FE64DC40",
    81: "93DAFB72 9F75CB74 8DC4E3EA",
    85: "86A60BC0 D587561D 4DAF23BE",
    91: "228E4BCF FC080146 C76641DE",
    93: "79AA4127 41EB3DB8 E20964C8",
    96: "E435373C 546BB51F 5BCCE65D",
    100: "3B7C04E9 80B3CF50 F1381CC5",
    103: "E652C347 6ED11BDA 6ED11BDA",
    107: "3F91996C B6FAE32B C6342437",
    118: "28011D29 4E7E3B05 2473FB97",
    7: "E88C4FE1 BBADF021 DEEF3E69",
    15: "F373D6FE 9EBB15E8 360DED83",
    45: "938E47E3 E771DBC6 97BFB175",
    75: "75C855B9 19488656 5A99AED2",
    88: "4E4CF260 5AF7E276 8BB123B5",
}


def inventory(suite, saved):
    original = saved.read_bytes()
    if (len(original) != 90111 or original[0x654:0x690] != bytes(60) or
            original[0x690:0x69f] != bytes.fromhex("010101010000000101000000000000")):
        raise AssertionError(f"Unexpected hand or items in {saved}")
    for kind, entries, x, handler in (("card", CARDS, 340, "4416f0"), ("item", ITEMS, 300, "445c14")):
        for number, (use, result) in enumerate(entries, 1):
            data = bytearray(original)
            if kind == "card":
                if not data[0x6cb+number]:
                    raise AssertionError(f"No copy of card {number} left")
                data[0x654] = number
                data[0x6cb+number] -= 1
            else:
                data[0x690:0x69f] = bytes(15)
                data[0x68f+number] = 1
            path = replay.directory(suite.work, "prepared-") / saved.name
            path.write_bytes(data)
            suite.run(f"{kind}-{number:02}", [*load(3), (50, x, 19), (78, 50, 160), (130, "shot use"),
                                              (195, 226, 217), (270, "shot result"), (300, "right"), (395, "end")],
                      {"use": use, "result": result}, [*loaded(3), f"[msg] 80 402 0 {number:x} handler {handler}"],
                      [path], prepared=True)


def stops(suite, tomorrow):
    if digest(tomorrow) != "dbf1a9a48af4758c80abd5a7908ed4171b942eeac9b834924649359a0302ab32":
        raise AssertionError("Unexpected USA autosave")
    record = tomorrow.read_bytes()
    if struct.unpack_from("<II", record, 0x274b) != (118, 40):
        raise AssertionError("Unexpected route table")
    route = [*range(1, 113), 114, 113, *range(115, 119)]
    for stop, hashes in STOPS.items():
        i = route.index(stop) - 11
        here, previous = route[i], route[i-1]
        node = 0x2773 + here*40
        x, y = struct.unpack_from("<hh", record, node)
        if previous not in struct.unpack_from("<4H", record, node+24):
            raise AssertionError(f"Disconnected path at {here}")
        path = change(suite, tomorrow, 95371, 0x80, struct.pack("<4h", 936, 1320, 96, 95),
                      struct.pack("<4h", x, y, here, previous))
        suite.run(f"stop-{stop}", [*load(0), (55, 224, 152), (445, "shot event"), (560, 196, 318),
                                   (690, "shot choice"), (760, "right"), (850, "down 32"), (860, "up 32"),
                                   (1110, "shot later"), (1170, "end")],
                  dict(zip(("event", "choice", "later"), hashes.split(), strict=True)), loaded(0), [path],
                  prepared=here != 96)


NEWS = (
    ("C0CB7745", "17451219"),
    ("C0CB7745", "17451219"),
    ("C0CB7745", "17451219"),
    ("C0CB7745", "17451219"),
    ("ACA031F3", "C45A7B76"),
    ("C0CB7745", "17451219"),
    ("42222841", "8E98DA6C"),
    ("E62760D9", "4426B0C4"),
    ("577D1DAD", "E7DBFA15"),
    ("2DFE9B43", "B9928DC4"),
    ("DCA76761", "099AC72D"),
    ("D593830D", "B50B772D"),
    ("0C9A7EF1", "E9F616D5"),
    ("7F7B14F0", "3955E0B1"),
    ("6836D2C4", "D87D3A7B"),
    ("49D547C6", "E4F6ABF4"),
    ("C0CB7745", "17451219"),
    ("B84636F6", "E794C22B"),
    ("04C13319", "7060B229"),
    ("D39FF5D8", "0A743A49"),
    ("FD9B81F2", "1C4D19C5"),
    ("4FE616F8", "C995DDB3"),
    ("008439E9", "EFB48C95"),
    ("D232BFD2", "E40F9483"),
    ("A187E271", "294490B0"),
    ("612DDFAF", "5A78D069"),
    ("739376E8", "1DDF017C"),
    ("B1500287", "94CF56F6"),
    ("C0CB7745", "17451219"),
    ("63D63A58", "BAD882F6"),
    ("B49BDE8F", "ACA10D02"),
    ("BFB11613", "DFBA70D3"),
    ("93AE36D0", "41F8EEDA"),
    ("F1766901", "031F11C4"),
    ("AACDE970", "403DC877"),
    ("4867D08E", "8D972407"),
)
FATE = (
    ("A475E6B8", "881397BE"),
    ("1AE8D233", "6A98CE81"),
    ("3458AD91", "FF05EF7E"),
    ("61D080C3", "616FD40F"),
    ("C5D98253", "A8EEE0E6"),
    ("F8AE944D", "C31F18CD"),
    ("A0ADC29A", "9294F0CC"),
    ("C2E7DB8E", "9294F0CC"),
    ("8856C686", "E87DC03E"),
    ("524B0215", "ED52DFD5"),
    ("3AF2AA87", "F2940FEB"),
    ("3AF2AA87", "F2940FEB"),
    ("320497B2", "AFF3A4EC"),
    ("320497B2", "AFF3A4EC"),
    ("186C7AE0", "D4BCF887"),
    ("186C7AE0", "D4BCF887"),
    ("186C7AE0", "D4BCF887"),
    ("3A642579", "2D9B15D6"),
    ("67D7FB2B", "4559ED36"),
    ("7A120626", "B8495BB7"),
    ("BEE9C16B", "ABF73B28"),
    ("3000054C", "E74F6060"),
    ("F6A77E06", "FC5185FE"),
    ("A7D75B9A", "0587BD15"),
    ("CB2AF2D4", "1B4ED5F7"),
    ("9EEAFFB0", "A18E35A3"),
    ("E6196195", "AFAFA62B"),
    ("6DC24559", "D4F08115"),
    ("96959274", "FC163FC0"),
    ("37AE4DB7", "FBCAC4F3"),
    ("CA1BB9E6", "9B0BAD06"),
    ("17352612", "978069D4"),
    ("3EFFD063", "F2940FEB"),
    ("320497B2", "AFF3A4EC"),
    ("3BF9CA8B", "9294F0CC"),
    ("D97A07E0", "9294F0CC"),
    ("88DB13A7", "877F1E72"),
)

def decks(suite, tomorrow):
    original = tomorrow.read_bytes()
    if len(original) != 95371 or struct.unpack_from("<II", original, 0x26f2) != (19, 7):
        raise AssertionError("Unexpected event cursors")
    for name, cases, here, start, index in (("news", NEWS, 8, 0x26fa, 19), ("fate", FATE, 2, 0x271e, 7)):
        if sorted(original[start:start+len(cases)]) != list(range(len(cases))):
            raise AssertionError(f"Invalid {name} deck")
        node = 0x2773+40*here
        x, y = struct.unpack_from("<hh", original, node)
        for number, (event, effect) in enumerate(cases):
            data = bytearray(original)
            struct.pack_into("<4h", data, 0x80, x, y, here, here-1)
            other = data.index(number, start, start+len(cases))
            data[start+index], data[other] = data[other], data[start+index]
            path = replay.directory(suite.work, "prepared-") / tomorrow.name
            path.write_bytes(data)
            suite.run(f"{name}-{number:02}", [*load(0), (55, 224, 152), (445, "shot event"),
                                              (560, 196, 318), (690, "shot effect"), (755, "end")],
                      {"event": event, "effect": effect}, loaded(0), [path], prepared=True)
