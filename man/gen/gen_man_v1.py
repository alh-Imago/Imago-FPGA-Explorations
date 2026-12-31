#!/usr/bin/env python3
"""gen_man_v1.py: writes the files in man/boards, man/modules and man/plans, all from here: do not edit those, edit this. After the pattern of the core project's tools/man_gen (gen_tang_nano_20k_man_v2.py, gen_kintex7_ypcb00338_man_v1.py), from which much of what stands here comes.
    python3 man/gen/gen_man_v1.py            writes them
    python3 man/gen/gen_man_v1.py --check    exit 1 if a file is not what would be written
CHIP facts of the Tang (sizes; name, bank and special use of every pin) are READ from the chip table of the open tools (pip install apycula msgpack), none is typed. BOARD facts are typed, each with its source.
ESP32: what a PIN can do belongs to the chip family (ESP32_CLASSIC), where it SITS to one board variant. A new variant is a new pair of rows, not a copy of the rest."""
import glob, importlib.metadata, json, lzma, os, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."); OUT = {}
import apycula, msgpack
DB = msgpack.unpackb(lzma.open(os.path.join(os.path.dirname(apycula.__file__), "GW2A-18C.msgpack.xz")).read(), raw=False, strict_map_key=False, use_list=False); T88 = DB["pinout"]["GW2AR-18C"]["QFN88"]; APY = importlib.metadata.version("apycula")
def tiles(letter): t = set(DB["tile_types"][letter]); return sum(x in t for row in DB["grid"] for x in row)
def chip(pin): loc, fn = T88[str(pin)]; return dict(chip=loc, bank=DB["pin_bank"][loc], **({"special": "/".join(fn)} if fn else {}))
P=lambda **k:k
def has(id,**more):
    """what a chip has, from its file in man/chips (gen_chips_v1.py writes that: run it first)"""
    d=json.load(open(H+"/chips/%s.json"%id)); h=d["has"]; return dict(part=d["part"],file=id,maker=d["maker"],**{k:h[k] for k in ("logic","logic_unit","registers","block_ram","block_ram_unit","multipliers")},**more,trust="read from the open tools' table, man/chips/%s.json"%id)
def dump(path,d):
    # one pin a line, the rest readable
    t=json.dumps(d,indent=1,ensure_ascii=False)
    import re
    t=re.sub(r'\{\n\s+"n": [^{}]*?\}',lambda m:re.sub(r'\s*\n\s*',' ',m[0]),t); t=re.sub(r'\{\n\s+"id": [^{}]*?\}',lambda m:re.sub(r'\s*\n\s*',' ',m[0]),t); t=re.sub(r'\[\n\s+("[^"\[\]]*",?\s*)+\]',lambda m:re.sub(r'\s*\n\s*',' ',m[0]) if len(m[0])<160 else m[0],t)
    json.loads(t); OUT[path]=t+"\n"
PICTURE_DIFFERS={"31":"IOB29A"}      # the maker's picture against the chip table; the tools go by the table
R=[("52","IOR39A","HDMI: EDID data"),("53","IOR38B","HDMI: EDID clock"),("71","IOT44A",""),("72","IOT40B",""),"3V3","GND",("79","IOT27B","colour LED (WS2812) data"),("86","IOT4A",""),("49","IOR49A","LCD backlight"),("55","IOR36B","audio I2S LRCK"),("48","IOR49B","LCD DE"),("51","IOR45A","audio amplifier on"),("54","IOR38A","audio I2S data"),("56","IOR36A","audio I2S clock"),("41","IOB43A","LCD R4"),("42","IOB42B","LCD R3"),("80","IOT27A","SD card D2"),("76","IOT30B",""),"GND","5V"]
L=["GND","3V3",("18","IOL49B","LED3"),("19","IOL51A","LED4"),("20","IOL51B","LED5"),("17","IOL49A","LED2"),("31","IOB29A","LCD B3"),("30","IOB14B","LCD B4"),("29","IOB14A","LCD B5"),("26","IOB6B","LCD VS"),("25","IOB6A","LCD HS"),("28","IOB8B","LCD B6"),("27","IOB8A","LCD B7"),("16","IOL47B","LED1"),("15","IOL47A","LED0"),("77","IOT30A","LCD clock"),("85","IOT4B","SD card D1"),("75","IOT34A",""),("74","IOT34B",""),("73","IOT40A","")]
SEEN={"71":"rw4 (in)","72":"rw1 to rw4 (in)","86":"rw1, rw2, rw4 (out)","53":"C1 tests, Oct (out)"}
def row(X):
    o=[]
    for i,x in enumerate(X,1):
        if isinstance(x,str): o.append(P(n=i,pin=x,kind={"GND":"ground"}.get(x,"supply out"),**({"take":"first"} if X is R and i in (5,6) else {}),**({} if x=="GND" else {"volts":3.3 if x=="3V3" else 5.0})))
        else: assert T88[x[0]][0]==x[1] or PICTURE_DIFFERS.get(x[0])==x[1],x; o.append(P(n=i,pin=x[0],kind="io",**chip(x[0]),**({"also":x[2]} if x[2] else {}),**({"seen":SEEN[x[0]]} if x[0] in SEEN else {})))
    return o
dump("man/boards/tang-nano-20k.json",dict(man="2.1",id="tang-nano-20k",short="Tang",name="Sipeed Tang Nano 20K",kind="fpga board",have="yes",usb=[dict(id="0403:6010",what="loading port (first), serial port (second)")],
 io=dict(volts=3.3,stands=3.3,trust="maker's picture: every bank on the rows at 3.3 V"),
 chip=dict(part="GW2AR-LV18QN88C8/I7",file="gw2ar-18c-qfn88",maker="Gowin",logic=tiles("M")*32,logic_unit="LUT4",registers=tiles("M")*24,block_ram=tiles("B"),block_ram_unit="blocks of 18 Kbit",multipliers=tiles("D")*4,ram_in_chip="8 MB SDRAM, 32 bits wide, %d ports that need no pins"%len(DB["sip_cst"]["GW2AR-18C"]["QFN88"]),trust="read from the chip table (Apicula %s) when this file was written"%APY),
 roles=[dict(id="clock",pin="4",dir="in",hz=27000000,trust="seen"),dict(id="uart_tx",pin="69",dir="out",also="to the PC over USB",trust="seen"),dict(id="uart_rx",pin="70",dir="in",also="from the PC over USB",trust="seen")]+[dict(id="led%d"%i,pin=str(15+i),dir="out",lit="low",trust="seen") for i in range(6)]+[dict(id="button1",pin="88",dir="in",also="S1; decides at power-up how the chip loads (MODE0): the tools must release it",trust="maker; as a reset it held the design (core ledger #896)"),dict(id="button2",pin="87",dir="in",also="S2; MODE1, as S1",trust="maker")]+[dict(id=i,pin=p,dir=d,also="microSD slot; no pull-ups known on the board",trust="two published designs; not tried here") for i,p,d in (("sd_clk","83","out"),("sd_cmd","82","both"),("sd_d0","84","both"),("sd_d1","85","both"),("sd_d2","80","both"),("sd_d3","81","both"))]+[dict(id=i,pin=p,dir="in",also="from the MS5351 clock chip, 27 MHz unless set otherwise",trust="published design; not tried here") for i,p in (("clock_b","10"),("clock_c","11"),("clock_d","13"))],
 pinfile=dict(format="cst",io="LVCMOS33",clock="PULL_MODE=NONE",out="DRIVE=8",up="PULL_MODE=UP",down="PULL_MODE=DOWN"),
 tools=dict(build="yosys synth_gowin, nextpnr-himbaechel, gowin_pack (open)",device="GW2AR-LV18QN88C8/I7",load="openFPGALoader -b tangnano20k FILE.fs",note="into SRAM: gone when the power goes"),
 hold="chip side towards you, USB-C at the top, HDMI at the bottom",numbers_printed=False,
 rows=[dict(name="right-hand row",count="up from the HDMI end",pins=row(R)),dict(name="left-hand row",count="up from the HDMI end",pins=row(L))],
 cautions=["Plug it in before a board that drives its pins; unplug that board first (31 Dec: 'no device found' until this was done; cause likely, not proved).","The 5th pin of the right-hand row is 3.3 V, between two that are used often.","The top pin of the right-hand row is 5 V: never to a signal pin.","73 to 76 are the pins the core project proposed for a fast link to the ESP32 (SPI): use them last."],
 trust=dict(rows="read from Sipeed's picture (31 Dec 2026); every name printed there is checked against the chip table when this file is written. One differs: pin 31 is IOB29A in the picture, IOB18A in the table; the tools go by the table",places_seen="right-hand row 3, 4, 6 and 8: found by counting and proved by builds rw1 to rw4 on the board"),
 sources=["https://wiki.sipeed.com/hardware/zh/tang/tang-nano-20k/assets/nano_20k/tang_nano_20k_pinlabel.png","core repository: docs/man/tang-nano-20k.man.json (MAN 1.2)"]))
# what a pin of the classic ESP32 (WROOM-32, 32D, 32E) can do. NOT for the S2, S3, C3, C6: other pins, other rules
N={**{x:("no","joined to the module's own flash: leave free") for x in "6 7 8 9 10 11".split()},"1":("no","USB serial, out"),"3":("no","USB serial, in"),**{x:("in","can only listen") for x in "34 35 36 39".split()},"0":("care","decides at power-up how it starts: low = waits for a program; BOOT button"),"2":("care","looked at when it starts"),"5":("care","looked at when it starts"),"12":("care","looked at when it starts: high here stops it from starting (its flash is a 3.3 V one)"),"15":("care","looked at when it starts")}
ES={"4":"rw4 (out)","16":"rw1, rw2, rw4 (in)","17":"rw1 to rw4 (out)","21":"C1 tests, Oct (in)"}
def er(X):
    o=[]
    for i,x in enumerate(X,1):
        if x=="GND": o.append(P(n=i,pin=x,kind="ground",**({"take":"first","also":"the corner, easy to find"} if X is ER and i==19 else {})))
        elif x in("3V3","5V"): o.append(P(n=i,pin=x,kind="supply out",volts=3.3 if x=="3V3" else 5.0))
        elif x=="EN": o.append(P(n=i,pin=x,kind="reset",also="low = reset"))
        else:
            k,a=N.get(x,("io","")); o.append(P(n=i,pin="IO"+x,kind={"no":"not free","in":"in only","care":"io, with care","io":"io"}[k],**({"also":a} if a else {}),**({"seen":ES[x]} if x in ES else {})))
    return o
# this variant: from the picture Alan sent of his board
ER=["6","7","8","15","2","0","4","16","17","5","18","19","GND","21","3","1","22","23","GND"]; EL=["5V","11","10","9","13","GND","12","14","27","26","25","33","32","35","34","39","36","EN","3V3"]
dump("man/boards/esp32-38pin-cp2102.json",dict(man="2.1",id="esp32-38pin-cp2102",short="ESP32",name="ESP32 board, 38 pins, ESP-WROOM-32, CP2102 (Alan's)",family="esp32 classic",variant="THIS ONE ONLY: 19 pins a side, micro-USB, square CP2102 chip, EN button left of the USB socket and IO0 (BOOT) right of it. ESP32 boards with 30 or 36 pins, or with an S2, S3, C3 or C6 chip, have other pins in other places: they need a file of their own",kind="controller",have="yes",usb=[dict(id="10c4:ea60",what="serial port and loading (says which USB chip it has, not which ESP32 board it is)")],
 io=dict(volts=3.3,stands=3.3,trust="general knowledge of the chip"),chip=dict(part="ESP32 (WROOM-32 module)",maker="Espressif",cores=2,trust="printed on the module in the picture; the kit's papers say WROOM-32E, the same family"),serial_ports="Serial = USB. Serial1 and Serial2 can go to any free pin",
 tools=dict(build="Arduino IDE, board 'ESP32 Dev Module'",load="Arduino IDE; hold BOOT (IO0) if it stays at 'Connecting'"),
 hold="metal can towards you, USB socket at the bottom",numbers_printed=False,
 rows=[dict(name="right-hand row",count="up from the USB end",pins=er(ER)),dict(name="left-hand row",count="up from the USB end",pins=er(EL))],
 cautions=["The bottom left pin is 5 V: never to a signal pin.","IO17, IO16 and IO4 stand next to each other (9th, 8th, 7th of the right-hand row); the pin below IO4 is IO0, which decides how the board starts."],
 trust=dict(rows="read from the picture Alan sent of his board (31 Dec 2026); what the pins can not do is general knowledge of the chip, in part also in that picture",places_seen="right-hand row 7, 8, 9 and the top GND: proved by builds rw1 to rw4"),
 sources=["picture sent by Alan, 31 Dec 2026"]))
O="GND VCCO AD21 AE22 AE23 V21 Y22 AF24 AB21 AB22 AD23 AC23 AD25 AA23 AA25 Y23 AD26 AB26 W23 Y25 W25 V23 U24 GND 5V".split(); V="GND VCCO AE21 AF22 AF23 W21 AA22 AF25 AC21 AC22 AD24 AC24 AE25 AB24 AB25 AA24 AE26 AC26 W24 Y26 W26 V24 U25 GND 5V".split(); assert len(set(O[2:23]+V[2:23]))==42
def q(X,s): return [P(n=s+2*i,pin=x,kind="ground") if x=="GND" else P(n=s+2*i,pin=x,kind="bank supply" if x=="VCCO" else "supply out",volts=3.3 if x=="VCCO" else 5.0,**({"also":"supply of bank 12, 3.3 V as delivered"} if x=="VCCO" else {})) if x in("VCCO","5V") else P(n=s+2*i,pin=x,kind="io") for i,x in enumerate(X)]
def ext(X):
    o=[]
    for i,x in enumerate(X,1):
        q=x[2:] if x.startswith("IO") else x[1:] if x[0]=="I" else {"TXD":"1","RXD":"3"}.get(x)
        if q is None: o.append(P(n=i,pin=x,kind="ground") if x=="GND" else P(n=i,pin=x,kind="supply out",volts=3.3 if x=="3V3" else 5.0))
        else:
            k,a=N.get(q,("io","")); a="; ".join(y for y in (a,"SD card slot of this board, if used" if q in ("14","15","2","4","12","13") else "") if y); o.append(P(n=i,pin="IO"+q,kind={"no":"not free","in":"in only","care":"io, with care","io":"io"}[k],**({"printed":x} if x!="IO"+q else {}),**({"also":a} if a else {})))
    return o
dump("man/boards/esp32-sunfounder-extension.json",dict(man="2.1",id="esp32-sunfounder-extension",short="Extension board",name="SunFounder ESP32 camera extension board (screw terminals)",kind="controller",family="esp32 classic",variant="the board of the SunFounder kit into which an ESP32 board is plugged",have="yes (kit, core ledger Oct 2026)",usb=[],io=dict(volts=3.3,stands=3.3,trust="kit papers"),
 hold="as in the photographs of 8 Oct 2026; the names are printed at the terminals",numbers_printed=True,rows=[dict(name="left block",count="down from the top",pins=ext("I36 I39 I34 I35 IO32 IO33 IO25 IO26 IO27 IO14 IO12 IO13 GND 5V".split())),dict(name="right block",count="down from the top",pins=ext("IO23 IO22 TXD RXD IO21 IO19 IO18 IO5 IO4 IO0 IO2 IO15 GND 3V3".split()))],
 cautions=["It has NO terminals for IO16 and IO17, which builds rw1 to rw4 use.","5 V is the last terminal of the left block: never to a signal pin.","Its camera socket and SD slot can use some of these pins too: not checked."],trust=dict(rows="labels read from three photographs by Alan (core MAN 1.2)",places_seen="none"),sources=["core repository: tools/man_gen/gen_tang_nano_20k_man_v2.py","https://docs.sunfounder.com/projects/esp32-starter-kit/en/latest/"]))
dump("man/boards/qmtech-xc7k325t.json",dict(man="2.1",id="qmtech-xc7k325t",short="QMTECH 325T",name="QMTECH XC7K325T development board",kind="fpga board",have="no (looked at, 31 Dec 2026)",usb=[],
 io=dict(volts=3.3,stands=3.3,trust="maker's manual V01"),chip=has("xc7k325t-ffg676",ram_on_board="256 MB DDR3 (needs a controller)"),
 roles=[dict(id="clock",pin="F22",dir="in",hz=50000000,trust="maker's manual")]+[dict(id="led%d"%i,pin=p,dir="out",lit="low",trust="maker's drawing") for i,p in enumerate(("R26","P26","N26"))],
 pinfile=dict(format="xdc",io="LVCMOS33",up="PULLUP true",down="PULLDOWN true"),
 tools=dict(build="Vivado, part xc7k325tffg676-1",load="JTAG, 6 pins, 3.3 V: 1 supply, 2 GND, 3 TCK, 4 TDO, 5 TDI, 6 TMS"),
 hold="pins numbered as in the manual's drawing: odd on one side, even on the other",numbers_printed="not known",
 rows=[dict(name="JP5, odd pins",count="1 to 49",pins=q(O,1)),dict(name="JP5, even pins",count="2 to 50",pins=q(V,2))],
 cautions=["JP5 pins 49 and 50 are 5 V, right beside signals.","Where pin 1 of JP5 is on the board: not known here. Find it before wiring."],
 trust=dict(rows="read from the drawing in the manual, figure 2-9; nothing tried",places_seen="none"),sources=["QMTECH XC7K325T Development Board User Manual V01 (25 Mar 2024)","https://www.aliexpress.com/item/1005006765717166.html"]))
dump("man/boards/kintex7-ypcb00338.json",dict(man="2.1",id="kintex7-ypcb00338",short="Kintex card",name="YPCB-00338 card, Kintex-7 480T",kind="fpga board",have="yes",usb=[dict(id="0403:6014",what="the programming cable (JTAG), not the card itself")],
 io=dict(volts=1.8,stands=1.8,trust="clock and lights are LVCMOS18 in the build files that run"),chip=has("xc7k480t-ffg1156"),
 roles=[dict(id="clock",pin="AA28",dir="in",hz=50000000,trust="seen; measured 49.9989 MHz over JTAG (core ledger #1242)")]+[dict(id="led%d"%i,pin=p,dir="out",lit="high",also=c,trust="seen; lit = high shown on 19 Oct (#1254)") for i,(p,c) in enumerate((("P30","red"),("M30","green"),("N30","yellow")))]+[dict(id="button1",pin="R28",dir="in",also="reset",trust="NOT PROVED: from an old board file, never used")],
 pinfile=dict(format="xdc",io="LVCMOS18",up="PULLUP true",down="PULLDOWN true"),
 tools=dict(build="Vivado, part xc7k480tffg1156-1",load="openFPGALoader -c ft232 FILE.bit",load_with="nix shell nixpkgs#openfpgaloader -c",note="SRAM only, never the flash; never a design that missed its timing"),
 hold="no pins to wire",numbers_printed=False,rows=[],jtag_idcode="0x23751093",cautions=["No pins to wire: only JTAG and PCIe. Which pin of the chip goes where: chips_v1.py kintex","Load into SRAM only, never the card's flash; never a design that missed its timing.","A steady green light is there without any design: probably power.","The speed grade (-1) has not been read from the chip."],trust=dict(rows="Alan, 19 Oct and Dec 2026",places_seen="none"),sources=["core repository: docs/man/kintex7-ypcb00338.man.json (MAN 1.0)"]))
dump("man/modules/sp3485-breakout.json",dict(man="2.1",id="sp3485-breakout",short="RS-485 module",name="SP3485 RS-485 breakout (DollaTek, after SparkFun BOB-10124)",kind="module",have="ordered 31 Dec 2026, two",io=dict(volts=3.3,stands=5.0,trust="listing: works at 3.3 V, inputs stand 5 V logic"),
 hold="names are printed on the back",numbers_printed=True,rows=[dict(name="to the board",count="by name",pins=[P(n=1,pin="3-5V",kind="supply in",volts=3.3,also="give it 3.3 V here: with 5 V its TX-O would be too high for our boards"),P(n=2,pin="RX-I",kind="in only",also="what is to go out on the pair"),P(n=3,pin="TX-O",kind="out only",also="what came in on the pair; let go while it talks"),P(n=4,pin="RTS",kind="in only",also="high = talk, low = listen"),P(n=5,pin="GND",kind="ground")]),dict(name="the pair",count="by name",pins=[P(n=1,pin="A",kind="line"),P(n=2,pin="B",kind="line"),P(n=3,pin="G",kind="ground")])],
 cautions=["TX-O is an OUTPUT of the module: it goes to the pin that listens.","If nothing comes, change A and B over at one end.","An end resistor is fitted (marked 221 in the listing's picture)."],trust=dict(rows="read from the pictures of the listing; the module has not been seen",places_seen="none"),sources=["Amazon listing, picture sent by Alan 31 Dec 2026","https://www.sparkfun.com/products/10124"]))
dump("man/modules/gy-neo6mv2.json",dict(man="2.1",id="gy-neo6mv2",short="GPS module",name="GY-NEO6MV2 GPS module with u-blox NEO-6M",kind="module",have="ordered 31 Dec 2026",io=dict(volts=3.3,stands=3.3,trust="written by others about this module; not measured"),serial=dict(baud=9600,format="8N1",speaks="NMEA text, once a second",trust="written by others; not seen"),
 hold="names are printed on the board",numbers_printed=True,rows=[dict(name="pins",count="by name; the order can differ",pins=[P(n=1,pin="VCC",kind="supply in",volts=3.3,also="3.3 V is enough by the listing (3 to 5 V)"),P(n=2,pin="RX",kind="in only",also="leave free"),P(n=3,pin="TX",kind="out only"),P(n=4,pin="GND",kind="ground")])],
 cautions=["The antenna needs sky; the first fix can take many minutes.","What it sends says where you are."],trust=dict(rows="names from the listing and from descriptions; the module has not been seen",places_seen="none"),sources=["Amazon listing B0DSZXR67Y"]))
S="tang-nano-20k"; Es="esp32-38pin-cp2102"; w=lambda what,a,b:dict(id=what,**{"from":a,"to":b})
dump("man/plans/rw1.json",dict(name="rw1",what="ESP32 sends Modbus, the Tang sends text back",boards={"T":S,"E":Es},wires=[w("Modbus from the ESP32","E:IO17","T:72"),w("text back","T:86","E:IO16"),w("ground","E:GND","T:GND")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"],["LINE_OUT","T:86","out"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))
dump("man/plans/rw2.json",dict(name="rw2",what="the Tang asks Modbus units, no modules",boards={"T":S,"E":Es},wires=[w("answers","E:IO17","T:72"),w("requests","T:86","E:IO16"),w("ground","E:GND","T:GND")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"],["LINE_OUT","T:86","out"],["LINE_DE","T:53","out","down"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))
dump("man/plans/rw2-rs485.json",dict(name="rw2 with RS-485 modules",what="the Tang asks Modbus units over a two-wire line",boards={"T":S,"E":Es,"M":"sp3485-breakout","N":"sp3485-breakout"},names={"M":"module at the Tang","N":"module at the ESP32"},wires=[w("talk","T:53","M:RTS"),w("came in","M:TX-O","T:72"),w("supply","T:3V3","M:3-5V"),w("ground","T:GND","M:GND"),w("to go out","T:86","M:RX-I"),w("pair A","M:A","N:A"),w("pair B","M:B","N:B"),w("pair ground","M:G","N:G"),w("talk","E:IO21","N:RTS"),w("came in","N:TX-O","E:IO16"),w("supply","E:3V3","N:3-5V"),w("ground","E:GND","N:GND"),w("to go out","E:IO17","N:RX-I")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"],["LINE_OUT","T:86","out"],["LINE_DE","T:53","out","down"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))
dump("man/plans/rw3.json",dict(name="rw3",what="the ESP32 plays a GPS receiver",boards={"T":S,"E":Es},wires=[w("GPS text","E:IO17","T:72"),w("ground","E:GND","T:GND")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))
dump("man/plans/rw3-gps.json",dict(name="rw3 with the GPS module",what="a real GPS receiver",boards={"T":S,"G":"gy-neo6mv2"},wires=[w("GPS text","G:TX","T:72"),w("supply","T:3V3","G:VCC"),w("ground","T:GND","G:GND")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))
dump("man/plans/rw4.json",dict(name="rw4",what="Modbus units and GPS at once, the ESP32 plays both",boards={"T":S,"E":Es},wires=[w("GPS text","E:IO4","T:71"),w("Modbus answers","E:IO17","T:72"),w("Modbus requests","T:86","E:IO16"),w("ground","E:GND","T:GND")],ports=[["BOARD_CLK","clock"],["UART_TX","uart_tx"]]+[["LINE_IN","T:72","in","up"],["GPS_IN","T:71","in","up"],["LINE_OUT","T:86","out"],["LINE_DE","T:53","out","down"]]+[["LED%d_N"%i,"led%d"%i] for i in range(5)]))

dump("man/boards/arria10-mustang-f100.json",dict(man="2.1",id="arria10-mustang-f100",short="Arria card",name="IEI Mustang-F100-A10, Arria 10 GX 660",kind="fpga board",have="yes (core project)",usb=[],
 io=dict(volts=1.8,stands=1.8,trust="NOT KNOWN: the build files of the core repository set no level; 1.8 V is only the careful guess"),jtag_idcode="0x02E250DD",chip=dict(part="10AX066H2F34E2SG",maker="Intel",logic=251680,logic_unit="ALM",block_ram=2131,block_ram_unit="blocks of 20 Kbit",multipliers=1687,trust="core MAN; block RAM worked out from its 43,642,880 bits"),
 roles=[dict(id="clock",pin="PIN_E23",dir="in",hz=100000000,trust="seen")]+[dict(id="led%d"%i,pin=p,dir="out",lit="low",trust="NOT PROVED: placed there by Quartus itself once, not known to be lights on the board") for i,p in enumerate(("PIN_AE7","PIN_AH2"))],
 pinfile=dict(format="qsf",family="Arria 10",up="WEAK_PULL_UP_RESISTOR ON"),
 tools=dict(build="Intel Quartus",device="10AX066H2F34E2SG",load="USB Blaster (JTAG)"),hold="no pins to wire",numbers_printed=False,rows=[],cautions=["No free pins known here: no outside line can be joined to it."],trust=dict(rows="none known",places_seen="none"),sources=["core repository: docs/man/mustang-f100-a10.man.json (MAN 1.0)"]))
def pmod(n,X,also={}): return dict(name=n,count="as PMOD sockets are numbered: 1 to 6 and 7 to 12, 1 beside the square pad",pins=[P(n=i,pin=x,kind="ground") if x=="GND" else P(n=i,pin=x,kind="supply out",volts=3.3) if x=="3V3" else P(n=i,pin=x,kind="io",**({"also":also[x]} if x in also else {})) for i,x in enumerate(X.split(),1)])
dump("man/boards/icebreaker.json",dict(man="3.0",id="icebreaker",short="iCEBreaker",name="iCEBreaker, Lattice iCE40UP5K",kind="fpga board",have="yes (core project: 'already in hand')",usb=[dict(id="0403:6010",what="loading and serial port. The Tang shows the same number; the name USB gives is what tells them apart",says="iCEBreaker")],
 io=dict(volts=3.3,stands=3.3,trust="general knowledge of the card, not measured"),chip=has("ice40up5k-sg48"),
 roles=[dict(id="clock",pin="35",dir="in",hz=12000000,trust="the card's own pin file"),dict(id="uart_tx",pin="9",dir="out",also="to the PC over USB",trust="the card's own pin file"),dict(id="uart_rx",pin="6",dir="in",also="from the PC over USB",trust="the card's own pin file"),dict(id="led0",pin="11",dir="out",lit="low",also="red",trust="the card's own pin file"),dict(id="led1",pin="37",dir="out",lit="low",also="green",trust="the card's own pin file"),dict(id="button1",pin="10",dir="in",also="pressed = low",trust="the card's own pin file")],
 pinfile=dict(format="pcf",up="-pullup yes"),tools=dict(build="yosys synth_ice40, nextpnr-ice40 --up5k --package sg48, icepack (open)",load="iceprog FILE.bin",note="writes the card's flash: it is still there after the power was off"),
 hold="go by the names printed at the sockets",numbers_printed="names of the sockets, as far as known",rows=[pmod("PMOD 1A","4 2 47 45 GND 3V3 3 48 46 44 GND 3V3"),pmod("PMOD 1B","43 38 34 31 GND 3V3 42 36 32 28 GND 3V3"),pmod("PMOD 2","27 25 21 19 GND 3V3 26 23 20 18 GND 3V3",{"26":"light LED1 of the small board","27":"light LED2 of the small board","25":"light LED3 of the small board","23":"light LED4 of the small board","21":"light LED5 of the small board","20":"button BTN1 of the small board","19":"button BTN2 of the small board","18":"button BTN3 of the small board"})],
 cautions=["Pins 6 and 12 of each PMOD socket are 3.3 V, right beside ground.","Small: 5,280 logic cells, a quarter of the Tang."],trust=dict(rows="pins: the card's own pin file; which hole of a socket is which: the PMOD numbering, not looked at on the card",places_seen="none in this repository"),sources=["man/gen/sources/icebreaker.pcf","core repository: archeology/shared/docs/hardware/HARDWARE_SETUP.md"]))
dump("man/plans/blink.json",dict(name="blink",what="the same design for every board: lights count the seconds",boards={},wires=[],ports=[["CLK","clock"],["LED[0]","led0"],["LED[1]","led1"]]))

def main():
    old = [p for d in ("boards", "modules", "plans") for p in glob.glob(H + "/%s/*.json" % d)]; want = {os.path.normpath(H + "/" + p[4:]): t for p, t in OUT.items()}
    if sys.argv[1:] == ["--check"]:
        stale = [p for p, t in want.items() if not os.path.exists(p) or open(p).read() != t] + [p for p in old if os.path.normpath(p) not in want]; print("\n".join("not as this script would write it: " + os.path.relpath(p, H) for p in stale) or "up to date: %d files" % len(want)); return bool(stale)
    for p, t in want.items(): os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "w").write(t)
    for p in old:
        if os.path.normpath(p) not in want: print("not from this script, left alone: " + os.path.relpath(p, H))
    print("%d files written" % len(want)); return 0
if __name__ == "__main__": sys.exit(main())
