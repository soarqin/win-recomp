"""Additional offline paths reached through the Win32 UI, including explicit Load."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Route:
    name: str
    events: str
    checkpoints: tuple[str, ...]
    last_event: str
    menu_load: bool = False


ENTER = Route("dungeon", """
3 list
10 menu 32853
15 wait 1029
20 shot
24 key 40
30 button 1
52 advance
65 list
70 frame
80 menu 32858
100 advance
115 frame
120 menu 32862
140 advance
158 list
164 frame
180 menu 57665
187 list
190 wait 1
195 button 1
""", (r"[file] read res\dun\DA_MONN00.TIL ok", "[frame] frame-70.bmp", "[frame] frame-164.bmp"),
    "195 button 1")

RESTORE = Route("dungeon-load", """
2 list
4 key 27
7 restore
25 advance
45 list
49 frame
58 menu 32859
80 advance
100 menu 32858
120 advance
140 menu 32858
162 advance
176 list
180 frame
188 menu 57665
201 list
210 wait 1
218 button 1
""", (r"[file] read res\dun\DA_MONN00.TIL ok", "[frame] frame-49.bmp", "[frame] frame-180.bmp"),
    "218 button 1", True)

RETIRE = Route("retire", """
3 list
8 menu 32811
18 wait 1
22 shot
26 button 1
60 wait 2
63 shot
68 button 2
81 list
85 shot
88 button 1
105 list
110 frame
118 menu 57665
""", (r"[file] read res\Evnt\ED_01.bmh ok", r"[file] read res\Evnt\EO_01.bmh ok",
      "[shell] disabled", "[menu] 57601 "), "118 menu 57665")

SHOPS = Route("shops", """
3 list
10 menu 32843
22 wait 1010
25 list
30 shot
35 pick 1000 0
40 button 1
70 list
75 shot
80 close
90 menu 32844
105 wait 1010
110 list
115 shot
120 pick 1000 0
125 button 1
138 list
145 advance
175 list
180 frame
225 menu 57665
237 wait 1
245 button 1
""", ("[control] ListBox 1000 ", "[control] Button 1010 ", "[frame] frame-180.bmp"),
    "245 button 1")

PURCHASE = Route("purchase-load", """
2 list
4 key 27
7 restore
25 advance
45 list
50 menu 32843
60 wait 1010
65 list
70 shot
80 close
94 list
100 frame
110 menu 57665
120 wait 1
125 button 1
""", ("[control] ListBox 1000 ", "[frame] frame-70.bmp"), "125 button 1", True)

BATTLE = Route("battle", """
3 list
8 menu 32840
20 wait 1091
24 pick 1177 0
32 button 1091
48 shot
54 button 1
80 advance
115 list
122 frame
130 menu 32878
140 wait 1
145 shot
152 button 2
165 menu 32872
170 view 370 195
186 list
190 frame
290 advance
340 list
345 frame
350 menu 57665
365 wait 1
370 shot
380 button 1
""", (r"[file] read res\Btl\BA_KAGE0.BMH ok", r"[file] read res\Btl\BA_KAZU.BMH ok",
      "[frame] frame-122.bmp", "[frame] frame-190.bmp", "[frame] frame-370.bmp"),
    "380 button 1")

LOAD = Route("party-load", """
2 list
4 key 27
7 restore
25 advance
45 list
50 frame
55 menu 32827
62 wait 1073
65 list
70 shot
74 key 27
84 list
94 close
100 wait 1
107 button 2
123 list
130 menu 40009
150 list
155 menu 57665
163 wait 1
170 button 1
""", ("[control] ListBox 1073 ", "[frame] frame-50.bmp", "[frame] frame-70.bmp", "[shell] disabled"),
    "170 button 1", True)
