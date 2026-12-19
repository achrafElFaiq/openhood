import os
from fastapi import FastAPI
import many
app = FastAPI(title="Big")

@app.get("/grid")
def grid():
    seen = set()
    total = sum([many.f0_0(seen), many.f0_1(seen), many.f0_2(seen), many.f0_3(seen), many.f0_4(seen), many.f0_5(seen), many.f0_6(seen), many.f0_7(seen), many.f0_8(seen), many.f0_9(seen), many.f0_10(seen), many.f0_11(seen), many.f0_12(seen), many.f0_13(seen), many.f0_14(seen), many.f0_15(seen), many.f0_16(seen), many.f0_17(seen), many.f0_18(seen), many.f0_19(seen), many.f0_20(seen), many.f0_21(seen), many.f0_22(seen), many.f0_23(seen), many.f0_24(seen), many.f0_25(seen), many.f0_26(seen), many.f0_27(seen), many.f0_28(seen), many.f0_29(seen), many.f0_30(seen), many.f0_31(seen), many.f0_32(seen), many.f0_33(seen), many.f0_34(seen), many.f0_35(seen), many.f0_36(seen), many.f0_37(seen), many.f0_38(seen), many.f0_39(seen), many.f0_40(seen), many.f0_41(seen), many.f0_42(seen), many.f0_43(seen), many.f0_44(seen), many.f0_45(seen), many.f0_46(seen), many.f0_47(seen), many.f0_48(seen), many.f0_49(seen)])
    return {"total": total, "functions": len(seen)}

@app.get("/deep")
def deep():
    return {"v": many.deep0(0)}

@app.get("/wide")
def wide():
    return {"v": sum([many.wide0(1), many.wide1(1), many.wide2(1), many.wide3(1), many.wide4(1), many.wide5(1), many.wide6(1), many.wide7(1), many.wide8(1), many.wide9(1), many.wide10(1), many.wide11(1), many.wide12(1), many.wide13(1), many.wide14(1), many.wide15(1), many.wide16(1), many.wide17(1), many.wide18(1), many.wide19(1), many.wide20(1), many.wide21(1), many.wide22(1), many.wide23(1), many.wide24(1), many.wide25(1), many.wide26(1), many.wide27(1), many.wide28(1), many.wide29(1), many.wide30(1), many.wide31(1), many.wide32(1), many.wide33(1), many.wide34(1), many.wide35(1), many.wide36(1), many.wide37(1), many.wide38(1), many.wide39(1), many.wide40(1), many.wide41(1), many.wide42(1), many.wide43(1), many.wide44(1), many.wide45(1), many.wide46(1), many.wide47(1), many.wide48(1), many.wide49(1), many.wide50(1), many.wide51(1), many.wide52(1), many.wide53(1), many.wide54(1), many.wide55(1), many.wide56(1), many.wide57(1), many.wide58(1), many.wide59(1), many.wide60(1), many.wide61(1), many.wide62(1), many.wide63(1), many.wide64(1), many.wide65(1), many.wide66(1), many.wide67(1), many.wide68(1), many.wide69(1), many.wide70(1), many.wide71(1), many.wide72(1), many.wide73(1), many.wide74(1), many.wide75(1), many.wide76(1), many.wide77(1), many.wide78(1), many.wide79(1), many.wide80(1), many.wide81(1), many.wide82(1), many.wide83(1), many.wide84(1), many.wide85(1), many.wide86(1), many.wide87(1), many.wide88(1), many.wide89(1), many.wide90(1), many.wide91(1), many.wide92(1), many.wide93(1), many.wide94(1), many.wide95(1), many.wide96(1), many.wide97(1), many.wide98(1), many.wide99(1), many.wide100(1), many.wide101(1), many.wide102(1), many.wide103(1), many.wide104(1), many.wide105(1), many.wide106(1), many.wide107(1), many.wide108(1), many.wide109(1), many.wide110(1), many.wide111(1), many.wide112(1), many.wide113(1), many.wide114(1), many.wide115(1), many.wide116(1), many.wide117(1), many.wide118(1), many.wide119(1)])}

@app.get("/big-answer")
def big_answer():
    return [{"i": i, "text": "word " * 20} for i in range(3000)]

@app.get("/bulk/r0", tags=["bulk 0"])
def bulk0():
    return {"i": 0}


@app.get("/bulk/r1", tags=["bulk 0"])
def bulk1():
    return {"i": 1}


@app.get("/bulk/r2", tags=["bulk 0"])
def bulk2():
    return {"i": 2}


@app.get("/bulk/r3", tags=["bulk 0"])
def bulk3():
    return {"i": 3}


@app.get("/bulk/r4", tags=["bulk 0"])
def bulk4():
    return {"i": 4}


@app.get("/bulk/r5", tags=["bulk 0"])
def bulk5():
    return {"i": 5}


@app.get("/bulk/r6", tags=["bulk 0"])
def bulk6():
    return {"i": 6}


@app.get("/bulk/r7", tags=["bulk 0"])
def bulk7():
    return {"i": 7}


@app.get("/bulk/r8", tags=["bulk 0"])
def bulk8():
    return {"i": 8}


@app.get("/bulk/r9", tags=["bulk 0"])
def bulk9():
    return {"i": 9}


@app.get("/bulk/r10", tags=["bulk 0"])
def bulk10():
    return {"i": 10}


@app.get("/bulk/r11", tags=["bulk 0"])
def bulk11():
    return {"i": 11}


@app.get("/bulk/r12", tags=["bulk 0"])
def bulk12():
    return {"i": 12}


@app.get("/bulk/r13", tags=["bulk 0"])
def bulk13():
    return {"i": 13}


@app.get("/bulk/r14", tags=["bulk 0"])
def bulk14():
    return {"i": 14}


@app.get("/bulk/r15", tags=["bulk 0"])
def bulk15():
    return {"i": 15}


@app.get("/bulk/r16", tags=["bulk 0"])
def bulk16():
    return {"i": 16}


@app.get("/bulk/r17", tags=["bulk 0"])
def bulk17():
    return {"i": 17}


@app.get("/bulk/r18", tags=["bulk 0"])
def bulk18():
    return {"i": 18}


@app.get("/bulk/r19", tags=["bulk 0"])
def bulk19():
    return {"i": 19}


@app.get("/bulk/r20", tags=["bulk 0"])
def bulk20():
    return {"i": 20}


@app.get("/bulk/r21", tags=["bulk 0"])
def bulk21():
    return {"i": 21}


@app.get("/bulk/r22", tags=["bulk 0"])
def bulk22():
    return {"i": 22}


@app.get("/bulk/r23", tags=["bulk 0"])
def bulk23():
    return {"i": 23}


@app.get("/bulk/r24", tags=["bulk 0"])
def bulk24():
    return {"i": 24}


@app.get("/bulk/r25", tags=["bulk 1"])
def bulk25():
    return {"i": 25}


@app.get("/bulk/r26", tags=["bulk 1"])
def bulk26():
    return {"i": 26}


@app.get("/bulk/r27", tags=["bulk 1"])
def bulk27():
    return {"i": 27}


@app.get("/bulk/r28", tags=["bulk 1"])
def bulk28():
    return {"i": 28}


@app.get("/bulk/r29", tags=["bulk 1"])
def bulk29():
    return {"i": 29}


@app.get("/bulk/r30", tags=["bulk 1"])
def bulk30():
    return {"i": 30}


@app.get("/bulk/r31", tags=["bulk 1"])
def bulk31():
    return {"i": 31}


@app.get("/bulk/r32", tags=["bulk 1"])
def bulk32():
    return {"i": 32}


@app.get("/bulk/r33", tags=["bulk 1"])
def bulk33():
    return {"i": 33}


@app.get("/bulk/r34", tags=["bulk 1"])
def bulk34():
    return {"i": 34}


@app.get("/bulk/r35", tags=["bulk 1"])
def bulk35():
    return {"i": 35}


@app.get("/bulk/r36", tags=["bulk 1"])
def bulk36():
    return {"i": 36}


@app.get("/bulk/r37", tags=["bulk 1"])
def bulk37():
    return {"i": 37}


@app.get("/bulk/r38", tags=["bulk 1"])
def bulk38():
    return {"i": 38}


@app.get("/bulk/r39", tags=["bulk 1"])
def bulk39():
    return {"i": 39}


@app.get("/bulk/r40", tags=["bulk 1"])
def bulk40():
    return {"i": 40}


@app.get("/bulk/r41", tags=["bulk 1"])
def bulk41():
    return {"i": 41}


@app.get("/bulk/r42", tags=["bulk 1"])
def bulk42():
    return {"i": 42}


@app.get("/bulk/r43", tags=["bulk 1"])
def bulk43():
    return {"i": 43}


@app.get("/bulk/r44", tags=["bulk 1"])
def bulk44():
    return {"i": 44}


@app.get("/bulk/r45", tags=["bulk 1"])
def bulk45():
    return {"i": 45}


@app.get("/bulk/r46", tags=["bulk 1"])
def bulk46():
    return {"i": 46}


@app.get("/bulk/r47", tags=["bulk 1"])
def bulk47():
    return {"i": 47}


@app.get("/bulk/r48", tags=["bulk 1"])
def bulk48():
    return {"i": 48}


@app.get("/bulk/r49", tags=["bulk 1"])
def bulk49():
    return {"i": 49}


@app.get("/bulk/r50", tags=["bulk 2"])
def bulk50():
    return {"i": 50}


@app.get("/bulk/r51", tags=["bulk 2"])
def bulk51():
    return {"i": 51}


@app.get("/bulk/r52", tags=["bulk 2"])
def bulk52():
    return {"i": 52}


@app.get("/bulk/r53", tags=["bulk 2"])
def bulk53():
    return {"i": 53}


@app.get("/bulk/r54", tags=["bulk 2"])
def bulk54():
    return {"i": 54}


@app.get("/bulk/r55", tags=["bulk 2"])
def bulk55():
    return {"i": 55}


@app.get("/bulk/r56", tags=["bulk 2"])
def bulk56():
    return {"i": 56}


@app.get("/bulk/r57", tags=["bulk 2"])
def bulk57():
    return {"i": 57}


@app.get("/bulk/r58", tags=["bulk 2"])
def bulk58():
    return {"i": 58}


@app.get("/bulk/r59", tags=["bulk 2"])
def bulk59():
    return {"i": 59}


@app.get("/bulk/r60", tags=["bulk 2"])
def bulk60():
    return {"i": 60}


@app.get("/bulk/r61", tags=["bulk 2"])
def bulk61():
    return {"i": 61}


@app.get("/bulk/r62", tags=["bulk 2"])
def bulk62():
    return {"i": 62}


@app.get("/bulk/r63", tags=["bulk 2"])
def bulk63():
    return {"i": 63}


@app.get("/bulk/r64", tags=["bulk 2"])
def bulk64():
    return {"i": 64}


@app.get("/bulk/r65", tags=["bulk 2"])
def bulk65():
    return {"i": 65}


@app.get("/bulk/r66", tags=["bulk 2"])
def bulk66():
    return {"i": 66}


@app.get("/bulk/r67", tags=["bulk 2"])
def bulk67():
    return {"i": 67}


@app.get("/bulk/r68", tags=["bulk 2"])
def bulk68():
    return {"i": 68}


@app.get("/bulk/r69", tags=["bulk 2"])
def bulk69():
    return {"i": 69}


@app.get("/bulk/r70", tags=["bulk 2"])
def bulk70():
    return {"i": 70}


@app.get("/bulk/r71", tags=["bulk 2"])
def bulk71():
    return {"i": 71}


@app.get("/bulk/r72", tags=["bulk 2"])
def bulk72():
    return {"i": 72}


@app.get("/bulk/r73", tags=["bulk 2"])
def bulk73():
    return {"i": 73}


@app.get("/bulk/r74", tags=["bulk 2"])
def bulk74():
    return {"i": 74}


@app.get("/bulk/r75", tags=["bulk 3"])
def bulk75():
    return {"i": 75}


@app.get("/bulk/r76", tags=["bulk 3"])
def bulk76():
    return {"i": 76}


@app.get("/bulk/r77", tags=["bulk 3"])
def bulk77():
    return {"i": 77}


@app.get("/bulk/r78", tags=["bulk 3"])
def bulk78():
    return {"i": 78}


@app.get("/bulk/r79", tags=["bulk 3"])
def bulk79():
    return {"i": 79}


@app.get("/bulk/r80", tags=["bulk 3"])
def bulk80():
    return {"i": 80}


@app.get("/bulk/r81", tags=["bulk 3"])
def bulk81():
    return {"i": 81}


@app.get("/bulk/r82", tags=["bulk 3"])
def bulk82():
    return {"i": 82}


@app.get("/bulk/r83", tags=["bulk 3"])
def bulk83():
    return {"i": 83}


@app.get("/bulk/r84", tags=["bulk 3"])
def bulk84():
    return {"i": 84}


@app.get("/bulk/r85", tags=["bulk 3"])
def bulk85():
    return {"i": 85}


@app.get("/bulk/r86", tags=["bulk 3"])
def bulk86():
    return {"i": 86}


@app.get("/bulk/r87", tags=["bulk 3"])
def bulk87():
    return {"i": 87}


@app.get("/bulk/r88", tags=["bulk 3"])
def bulk88():
    return {"i": 88}


@app.get("/bulk/r89", tags=["bulk 3"])
def bulk89():
    return {"i": 89}


@app.get("/bulk/r90", tags=["bulk 3"])
def bulk90():
    return {"i": 90}


@app.get("/bulk/r91", tags=["bulk 3"])
def bulk91():
    return {"i": 91}


@app.get("/bulk/r92", tags=["bulk 3"])
def bulk92():
    return {"i": 92}


@app.get("/bulk/r93", tags=["bulk 3"])
def bulk93():
    return {"i": 93}


@app.get("/bulk/r94", tags=["bulk 3"])
def bulk94():
    return {"i": 94}


@app.get("/bulk/r95", tags=["bulk 3"])
def bulk95():
    return {"i": 95}


@app.get("/bulk/r96", tags=["bulk 3"])
def bulk96():
    return {"i": 96}


@app.get("/bulk/r97", tags=["bulk 3"])
def bulk97():
    return {"i": 97}


@app.get("/bulk/r98", tags=["bulk 3"])
def bulk98():
    return {"i": 98}


@app.get("/bulk/r99", tags=["bulk 3"])
def bulk99():
    return {"i": 99}


@app.get("/bulk/r100", tags=["bulk 4"])
def bulk100():
    return {"i": 100}


@app.get("/bulk/r101", tags=["bulk 4"])
def bulk101():
    return {"i": 101}


@app.get("/bulk/r102", tags=["bulk 4"])
def bulk102():
    return {"i": 102}


@app.get("/bulk/r103", tags=["bulk 4"])
def bulk103():
    return {"i": 103}


@app.get("/bulk/r104", tags=["bulk 4"])
def bulk104():
    return {"i": 104}


@app.get("/bulk/r105", tags=["bulk 4"])
def bulk105():
    return {"i": 105}


@app.get("/bulk/r106", tags=["bulk 4"])
def bulk106():
    return {"i": 106}


@app.get("/bulk/r107", tags=["bulk 4"])
def bulk107():
    return {"i": 107}


@app.get("/bulk/r108", tags=["bulk 4"])
def bulk108():
    return {"i": 108}


@app.get("/bulk/r109", tags=["bulk 4"])
def bulk109():
    return {"i": 109}


@app.get("/bulk/r110", tags=["bulk 4"])
def bulk110():
    return {"i": 110}


@app.get("/bulk/r111", tags=["bulk 4"])
def bulk111():
    return {"i": 111}


@app.get("/bulk/r112", tags=["bulk 4"])
def bulk112():
    return {"i": 112}


@app.get("/bulk/r113", tags=["bulk 4"])
def bulk113():
    return {"i": 113}


@app.get("/bulk/r114", tags=["bulk 4"])
def bulk114():
    return {"i": 114}


@app.get("/bulk/r115", tags=["bulk 4"])
def bulk115():
    return {"i": 115}


@app.get("/bulk/r116", tags=["bulk 4"])
def bulk116():
    return {"i": 116}


@app.get("/bulk/r117", tags=["bulk 4"])
def bulk117():
    return {"i": 117}


@app.get("/bulk/r118", tags=["bulk 4"])
def bulk118():
    return {"i": 118}


@app.get("/bulk/r119", tags=["bulk 4"])
def bulk119():
    return {"i": 119}


@app.get("/bulk/r120", tags=["bulk 4"])
def bulk120():
    return {"i": 120}


@app.get("/bulk/r121", tags=["bulk 4"])
def bulk121():
    return {"i": 121}


@app.get("/bulk/r122", tags=["bulk 4"])
def bulk122():
    return {"i": 122}


@app.get("/bulk/r123", tags=["bulk 4"])
def bulk123():
    return {"i": 123}


@app.get("/bulk/r124", tags=["bulk 4"])
def bulk124():
    return {"i": 124}


@app.get("/bulk/r125", tags=["bulk 5"])
def bulk125():
    return {"i": 125}


@app.get("/bulk/r126", tags=["bulk 5"])
def bulk126():
    return {"i": 126}


@app.get("/bulk/r127", tags=["bulk 5"])
def bulk127():
    return {"i": 127}


@app.get("/bulk/r128", tags=["bulk 5"])
def bulk128():
    return {"i": 128}


@app.get("/bulk/r129", tags=["bulk 5"])
def bulk129():
    return {"i": 129}


@app.get("/bulk/r130", tags=["bulk 5"])
def bulk130():
    return {"i": 130}


@app.get("/bulk/r131", tags=["bulk 5"])
def bulk131():
    return {"i": 131}


@app.get("/bulk/r132", tags=["bulk 5"])
def bulk132():
    return {"i": 132}


@app.get("/bulk/r133", tags=["bulk 5"])
def bulk133():
    return {"i": 133}


@app.get("/bulk/r134", tags=["bulk 5"])
def bulk134():
    return {"i": 134}


@app.get("/bulk/r135", tags=["bulk 5"])
def bulk135():
    return {"i": 135}


@app.get("/bulk/r136", tags=["bulk 5"])
def bulk136():
    return {"i": 136}


@app.get("/bulk/r137", tags=["bulk 5"])
def bulk137():
    return {"i": 137}


@app.get("/bulk/r138", tags=["bulk 5"])
def bulk138():
    return {"i": 138}


@app.get("/bulk/r139", tags=["bulk 5"])
def bulk139():
    return {"i": 139}


@app.get("/bulk/r140", tags=["bulk 5"])
def bulk140():
    return {"i": 140}


@app.get("/bulk/r141", tags=["bulk 5"])
def bulk141():
    return {"i": 141}


@app.get("/bulk/r142", tags=["bulk 5"])
def bulk142():
    return {"i": 142}


@app.get("/bulk/r143", tags=["bulk 5"])
def bulk143():
    return {"i": 143}


@app.get("/bulk/r144", tags=["bulk 5"])
def bulk144():
    return {"i": 144}


@app.get("/bulk/r145", tags=["bulk 5"])
def bulk145():
    return {"i": 145}


@app.get("/bulk/r146", tags=["bulk 5"])
def bulk146():
    return {"i": 146}


@app.get("/bulk/r147", tags=["bulk 5"])
def bulk147():
    return {"i": 147}


@app.get("/bulk/r148", tags=["bulk 5"])
def bulk148():
    return {"i": 148}


@app.get("/bulk/r149", tags=["bulk 5"])
def bulk149():
    return {"i": 149}

if os.environ.get("WITH_OPENHOOD") == "1":
    from openhood import openhood
    openhood(app, port=int(os.environ["DASH_PORT"]))
