import math, zlib, struct, os, sys

SS = 2
W = H = 1024
FBW, FBH = W*SS, H*SS
FB = bytearray(FBW*FBH*3)

def C(h):
    return ((h>>16)&255, (h>>8)&255, h&255)

def _blend(px, i, r, g, b, a):
    if a >= 1.0:
        px[i] = r; px[i+1] = g; px[i+2] = b
    else:
        px[i] = int(px[i]*(1-a)+r*a)
        px[i+1] = int(px[i+1]*(1-a)+g*a)
        px[i+2] = int(px[i+2]*(1-a)+b*a)

def span(y, x0, x1, color, alpha=1.0):
    y = int(y*SS); x0 = int(x0*SS); x1 = int(x1*SS)
    if y < 0 or y >= FBH or x1 < 0 or x0 >= FBW: return
    if x0 < 0: x0 = 0
    if x1 > FBW: x1 = FBW
    if x1 <= x0: return
    r, g, b = color
    row = y*FBW*3
    if alpha >= 1.0:
        FB[row+x0*3:row+x1*3] = bytes((r, g, b))*(x1-x0)
    else:
        a = alpha; ia = 1-a
        for x in range(x0, x1):
            i = row+x*3
            FB[i] = int(FB[i]*ia+r*a)
            FB[i+1] = int(FB[i+1]*ia+g*a)
            FB[i+2] = int(FB[i+2]*ia+b*a)

def rect(x, y, w, h, color, alpha=1.0):
    x0, y0 = int(y*SS), int((y+h)*SS)
    for yy in range(max(0, y0), min(FBH, y0)):
        pass
    ya = int(y*SS); yb = int((y+h)*SS)
    for yy in range(max(0, ya), min(FBH, yb)):
        span(yy/SS, x, x+w, color, alpha)

def vgrad(x, y, w, h, c1, c2):
    ya = int(y*SS); yb = int((y+h)*SS)
    n = max(1, yb-ya)
    for k in range(max(0, ya), min(FBH, yb)):
        t = (k-ya)/n
        c = (int(c1[0]+(c2[0]-c1[0])*t), int(c1[1]+(c2[1]-c1[1])*t), int(c1[2]+(c2[2]-c1[2])*t))
        span(k/SS, x, x+w, c, 1.0)

def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    ya = int((cy-ry)*SS); yb = int((cy+ry)*SS)
    for yy in range(max(0, ya), min(FBH, yb)):
        ty = (yy/SS-cy)/ry if ry else 0
        d = 1-ty*ty
        if d <= 0: continue
        dx = rx*math.sqrt(d)
        span(yy/SS, cx-dx, cx+dx, color, alpha)

def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)

def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    ya = max(0, int(min(ys)*SS)); yb = min(FBH, int(max(ys)*SS)+1)
    n = len(points)
    for yy in range(ya, yb):
        y = yy/SS
        xs = []
        for i in range(n):
            x1, y1 = points[i]; x2, y2 = points[(i+1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1+(y-y1)*(x2-x1)/(y2-y1))
        xs.sort()
        for i in range(0, len(xs)-1, 2):
            span(y, xs[i], xs[i+1], color, alpha)

def rrect(x, y, w, h, r, color, alpha=1.0):
    r = min(r, w/2, h/2)
    rect(x+r, y, w-2*r, h, color, alpha)
    rect(x, y+r, w, h-2*r, color, alpha)
    for k in range(int(r*SS)+1):
        t = k/(r*SS) if r else 0
        dx = r*math.sqrt(max(0, 1-t*t))
        yy = y+r-t
        span(yy, x+r-dx, x+w-r+dx, color, alpha)
        span(y+h-r+t, x+r-dx, x+w-r+dx, color, alpha)

def line(x1, y1, x2, y2, width, color, alpha=1.0):
    d = math.hypot(x2-x1, y2-y1)
    steps = max(1, int(d*SS))
    r = width/2
    for i in range(steps+1):
        t = i/steps
        circle(x1+(x2-x1)*t, y1+(y2-y1)*t, r, color, alpha)

def polyline(points, width, color, alpha=1.0):
    for i in range(len(points)-1):
        x1, y1 = points[i]; x2, y2 = points[i+1]
        line(x1, y1, x2, y2, width, color, alpha)

def bezier(p0, p1, p2, p3, width, color, alpha=1.0):
    pts = []
    for i in range(33):
        t = i/32
        mt = 1-t
        x = mt*mt*mt*p0[0]+3*mt*mt*t*p1[0]+3*mt*t*t*p2[0]+t*t*t*p3[0]
        y = mt*mt*mt*p0[1]+3*mt*mt*t*p1[1]+3*mt*t*t*p2[1]+t*t*t*p3[1]
        pts.append((x, y))
    polyline(pts, width, color, alpha)

def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
    steps = max(2, int(abs(a1-a0)*max(rx, ry)/4)+2)
    pts = []
    for i in range(steps+1):
        t = a0+(a1-a0)*i/steps
        pts.append((cx+rx*math.cos(t), cy+ry*math.sin(t)))
    polyline(pts, width, color, alpha)

def ring(cx, cy, rx, ry, width, color, alpha=1.0):
    arc(cx, cy, rx, ry, 0, 2*math.pi, width, color, alpha)

def heart(cx, cy, size, color, alpha=1.0):
    pts = []
    for i in range(65):
        t = i/64*math.pi*2
        x = 16*math.sin(t)**3
        y = 13*math.cos(t)-5*math.cos(2*t)-2*math.cos(3*t)-math.cos(4*t)
        pts.append((cx+x*size/16, cy-y*size/16))
    polygon(pts, color, alpha)

def sparkle(cx, cy, size, color, alpha=1.0):
    pts = []
    for i in range(8):
        t = i*math.pi/4
        r = size if i % 2 == 0 else size*0.28
        pts.append((cx+r*math.cos(t), cy+r*math.sin(t)))
    polygon(pts, color, alpha)

def downsample():
    rgb = bytearray(W*H*3)
    row = FBW*3
    for y in range(H):
        s0 = 2*y*row; s1 = s0+row
        d = y*W*3
        for x in range(W):
            a = s0+x*6; b = s1+x*6
            rgb[d] = (FB[a]+FB[a+3]+FB[b]+FB[b+3])//4
            rgb[d+1] = (FB[a+1]+FB[a+4]+FB[b+1]+FB[b+4])//4
            rgb[d+2] = (FB[a+2]+FB[a+5]+FB[b+2]+FB[b+5])//4
            d += 3
    return rgb

def write_png(path, rgb):
    def chunk(tag, data):
        c = struct.pack('>I', len(data))+tag+data
        return c+struct.pack('>I', zlib.crc32(tag+data) & 0xffffffff)
    raw = b''.join(b'\x00'+bytes(rgb[y*W*3:(y+1)*W*3]) for y in range(H))
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
    png += chunk(b'IDAT', zlib.compress(raw, 9))
    png += chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)

ORANGE = (232, 145, 58)
ORANGE_D = (200, 116, 34)
CREAM = (250, 240, 220)
TEAL = (32, 96, 100)
TEAL_D = (22, 70, 74)
WHITE = (250, 250, 250)
PINK = (244, 160, 160)
DARK = (40, 34, 30)

def shiba():
    # curled tail behind left side
    arc(215, 560, 60, 55, 2.4, 5.6, 34, ORANGE)
    arc(215, 560, 34, 30, 2.6, 5.4, 22, ORANGE)
    circle(258, 512, 16, CREAM)
    # body
    ellipse(400, 640, 190, 150, ORANGE)
    ellipse(400, 690, 110, 95, CREAM)
    # shading on body/head
    ellipse(330, 640, 60, 130, ORANGE_D, 0.25)
    # apron
    polygon([(310, 540), (490, 540), (505, 745), (295, 745)], TEAL)
    line(360, 470, 330, 545, 8, TEAL_D)
    line(440, 470, 470, 545, 8, TEAL_D)
    rect(295, 700, 210, 16, TEAL_D)
    rrect(355, 610, 90, 70, 10, TEAL_D, 0.0)
    rrect(357, 612, 86, 66, 9, TEAL, 1.0)
    rrect(355, 610, 90, 70, 10, TEAL_D, 0.0)
    # pocket outline
    for k in range(int(10*SS)+1):
        t = k/(10*SS)
        dx = 10*math.sqrt(max(0, 1-t*t))
        pass
    rrect(355, 610, 90, 70, 10, TEAL, 0.0)
    # pocket border via thin rrect strokes
    rrect(353, 608, 94, 74, 11, TEAL_D, 0.0)
    heart(400, 645, 26, CREAM)
    # ears
    polygon([(300, 250), (255, 120), (360, 195)], ORANGE)
    polygon([(500, 250), (545, 120), (440, 195)], ORANGE)
    polygon([(305, 235), (280, 155), (345, 200)], PINK, 0.9)
    polygon([(495, 235), (520, 155), (455, 200)], PINK, 0.9)
    polygon([(300, 245), (268, 140), (330, 195)], ORANGE_D, 0.35)
    polygon([(500, 245), (532, 140), (470, 195)], ORANGE_D, 0.35)
    # head
    ellipse(400, 360, 150, 125, ORANGE)
    ellipse(400, 300, 55, 40, CREAM)  # forehead blaze
    ellipse(320, 415, 75, 60, CREAM)  # left cheek
    ellipse(480, 415, 75, 60, CREAM)  # right cheek
    ellipse(400, 455, 60, 40, CREAM)  # chin/muzzle
    # head shading + highlight
    ellipse(310, 360, 45, 105, ORANGE_D, 0.22)
    ellipse(400, 275, 40, 22, (255, 235, 205), 0.5)
    # barista cap band
    rrect(300, 232, 200, 34, 14, TEAL)
    circle(400, 250, 12, TEAL_D)
    line(400, 250, 400, 268, 6, TEAL_D)
    # eyes looking down-right
    ellipse(345, 385, 17, 21, DARK)
    ellipse(455, 385, 17, 21, DARK)
    circle(351, 378, 6, WHITE)
    circle(461, 378, 6, WHITE)
    # concentration eyebrows
    line(322, 348, 362, 360, 9, DARK)
    line(478, 348, 438, 360, 9, DARK)
    # nose
    ellipse(400, 425, 16, 11, DARK)
    circle(395, 421, 4, WHITE, 0.85)
    # mouth w shape
    arc(385, 440, 14, 12, 0.2, 2.6, 4, DARK)
    arc(415, 440, 14, 12, 0.5, 2.9, 4, DARK)
    # tongue tip
    ellipse(428, 452, 8, 11, (235, 110, 110))
    # rosy cheeks
    ellipse(305, 425, 22, 14, PINK, 0.55)
    ellipse(495, 425, 22, 14, PINK, 0.55)
    # whisker dots
    for wx, wy in [(285, 400), (285, 418), (292, 434), (515, 400), (515, 418), (508, 434)]:
        circle(wx, wy, 2.5, DARK, 0.7)
    # right arm (viewer right) reaching to pitcher position
    line(470, 560, 560, 620, 40, WHITE)
    line(560, 620, 615, 645, 34, WHITE)
    circle(620, 640, 26, ORANGE)
    for i in range(3):
        line(620, 640, 640+i*4, 628+i*10, 5, ORANGE_D, 0.8)
    # left arm resting near counter
    line(330, 570, 420, 660, 38, WHITE)
    line(420, 660, 560, 730, 32, WHITE)
    circle(640, 742, 24, ORANGE)
    for i in range(3):
        circle(622+i*14, 730, 7, CREAM)

def scene():
    # cafe background
    vgrad(0, 0, 1024, 1024, (252, 238, 214), (240, 205, 170))
    circle(400, 500, 420, (255, 240, 215), 0.35)
    circle(705, 720, 300, (255, 235, 205), 0.3)
    # arched window (right side)
    wx, wy, ww, wh = 640, 90, 320, 470
    rrect(wx, wy, ww, wh-ww/2, ww/2, (225, 215, 195))
    ellipse(wx+ww/2, wy+ww/2, ww/2, ww/2, (225, 215, 195))
    rrect(wx+8, wy+8, ww-16, wh-ww/2-8, (ww-16)/2, (200, 224, 232))
    ellipse(wx+ww/2, wy+ww/2, ww/2-8, ww/2-8, (200, 224, 232))
    # sun + hills + buildings inside window
    circle(wx+ww-70, wy+90, 38, (250, 225, 160), 0.9)
    ellipse(wx+ww/2, wy+wh-60, ww/2, 90, (120, 150, 105))
    ellipse(wx+ww/2-60, wy+wh-40, ww/3, 70, (100, 135, 90))
    for bx, bh in [(wx+40, 60), (wx+90, 85), (wx+150, 55), (wx+200, 70)]:
        rect(bx, wy+wh-120-bh, 34, bh, (180, 160, 145))
    # window frame strokes + mullions
    line(wx, wy+ww/2, wx+ww, wy+ww/2, 8, WHITE)
    line(wx+ww/2, wy+ww/2, wx+ww/2, wy+wh, 8, WHITE)
    line(wx, wy+wh-ww/4, wx+ww, wy+wh-ww/4, 8, WHITE)
    line(wx+ww/4, wy+ww/2, wx+ww/4, wy+wh, 8, WHITE)
    line(wx+3*ww/4, wy+ww/2, wx+3*ww/4, wy+wh, 8, WHITE)
    # pendant lamps
    for lx, shade in [(180, (196, 90, 60)), (850, TEAL)]:
        line(lx, 0, lx, 150, 4, DARK)
        polygon([(lx-55, 210), (lx+55, 210), (lx+22, 150), (lx-22, 150)], shade)
        circle(lx, 222, 14, (255, 220, 150))
        circle(lx, 224, 34, (255, 220, 150), 0.35)
    # bunting across top
    bezier((0, 60), (256, 130), (768, 20), (1024, 80), 5, DARK)
    flagc = [TEAL, (196, 90, 60), CREAM, (222, 170, 60)]
    for i in range(9):
        t = (i+0.5)/9
        mt = 1-t
        fx = 3*mt*mt*t*256+3*mt*t*t*768+t*t*t*1024
        fy = 3*mt*mt*t*130+3*mt*t*t*20+t*t*t*80
        polygon([(fx-16, fy), (fx+16, fy), (fx, fy+34)], flagc[i % 4])
    # menu board on left wall
    rrect(60, 300, 190, 170, 10, TEAL_D)
    rrect(66, 306, 178, 158, 8, TEAL)
    for i, my in enumerate((340, 375, 410, 445)):
        line(84, my, 200, my, 4, CREAM, 0.9)
        circle(78, my-2, 3, CREAM, 0.9)
    # tiny cup icon on menu
    rrect(150, 328, 26, 18, 4, CREAM, 0.9)
    arc(178, 336, 8, 6, -0.9, 0.9, 3, CREAM, 0.9)
    # shelf on left wall
    rect(50, 540, 230, 12, (150, 105, 65))
    rect(50, 552, 230, 4, (110, 75, 45))
    polygon([(60, 552), (60, 578), (78, 552)], (110, 75, 45))
    polygon([(270, 552), (270, 578), (252, 552)], (110, 75, 45))
    # jars/cups on shelf
    rrect(80, 495, 34, 45, 6, (196, 90, 60))
    rect(78, 490, 38, 8, (150, 60, 40))
    rrect(140, 500, 30, 40, 5, TEAL)
    rect(138, 495, 34, 7, TEAL_D)
    rrect(200, 505, 36, 35, 5, (222, 170, 60))
    rect(198, 500, 40, 7, (170, 125, 45))
    # wooden counter
    rect(0, 775, 1024, 249, (140, 95, 60))
    for px in range(60, 1024, 128):
        line(px, 775, px, 1024, 4, (110, 72, 42), 0.6)
    rect(0, 740, 1024, 40, (185, 130, 80))
    line(0, 742, 1024, 742, 4, (215, 165, 110), 0.7)
    rect(0, 772, 1024, 8, (90, 58, 35), 0.5)
    # soft shadows on countertop
    ellipse(705, 800, 90, 16, (60, 40, 25), 0.25)
    ellipse(400, 765, 150, 20, (60, 40, 25), 0.2)
    # potted plant far right on counter
    polygon([(895, 740), (945, 740), (938, 800), (902, 800)], (185, 100, 60))
    rect(893, 732, 54, 10, (160, 82, 45))
    line(920, 735, 920, 690, 5, (70, 110, 60))
    line(920, 710, 895, 675, 4, (70, 110, 60))
    line(920, 710, 948, 672, 4, (70, 110, 60))
    ellipse(920, 660, 14, 30, (90, 140, 80))
    ellipse(888, 668, 22, 12, (90, 140, 80))
    ellipse(952, 664, 22, 12, (90, 140, 80))
    ellipse(905, 645, 12, 22, (110, 160, 90))
    ellipse(938, 642, 12, 22, (110, 160, 90))
    # glass jar of coffee beans far left on counter
    rrect(85, 690, 50, 55, 8, (235, 245, 250), 0.45)
    rect(82, 683, 56, 9, (150, 105, 65))
    for by in range(700, 740, 9):
        for bx in range(92, 130, 11):
            circle(bx+(by//9 % 2)*5, by, 3.5, (95, 60, 35), 0.9)
    ellipse(110, 742, 34, 6, (60, 40, 25), 0.25)
    shiba()
    # milk pitcher held at raised paw, leaning right toward cup
    STEEL = (205, 210, 215); STEEL_D = (150, 155, 160); STEEL_L = (235, 238, 240)
    polygon([(590, 545), (710, 590), (715, 660), (600, 655)], STEEL)
    polygon([(687, 585), (710, 590), (715, 660), (690, 655)], STEEL_D, 0.6)
    polygon([(603, 552), (615, 556), (620, 650), (604, 650)], STEEL_L, 0.8)
    # spout pointing down-right, tip at (715,660)
    polygon([(710, 590), (732, 632), (715, 660), (706, 650)], STEEL)
    polygon([(715, 660), (706, 650), (715, 660), (715, 668)], STEEL_D, 0.5)
    # milk surface at slanted top opening (offset centers)
    ellipse(650, 568, 58, 12, (250, 246, 238))
    ellipse(660, 572, 48, 8, (240, 232, 220), 0.7)
    # handle arc stroke on left side
    arc(585, 600, 32, 36, 0.6, 2.6, 12, STEEL_D)
    # orange paw overlapping handle so it reads held
    circle(608, 595, 30, ORANGE)
    for i in range(3):
        circle(592+i*4, 573+i*12, 8, ORANGE_D, 0.8)
    # milk stream: thick alpha under, solid cream over, thin white core
    bezier((715, 660), (714, 680), (713, 700), (712, 718), 16, CREAM, 0.5)
    bezier((715, 660), (714, 680), (713, 700), (712, 718), 9, (250, 246, 238))
    bezier((715, 660), (714, 680), (713, 700), (712, 718), 4, WHITE)
    # splash dots + sparkles at impact
    for sx, sy, sr in [(694, 714, 5), (730, 712, 6), (712, 706, 4), (700, 722, 4), (724, 724, 5)]:
        circle(sx, sy, sr, CREAM, 0.85)
    sparkle(688, 706, 12, WHITE, 0.9)
    sparkle(736, 708, 10, WHITE, 0.9)
    sparkle(712, 700, 9, WHITE, 0.8)
    # saucer
    ellipse(710, 820, 150, 26, TEAL)
    ellipse(710, 818, 124, 18, CREAM)
    ellipse(710, 818, 110, 14, TEAL, 0.4)
    # cup body y~705..798
    polygon([(605, 712), (805, 712), (788, 790), (622, 790)], TEAL)
    ellipse(705, 790, 83, 14, TEAL)
    polygon([(760, 714), (805, 712), (788, 790), (762, 788)], TEAL_D, 0.55)
    polygon([(622, 716), (642, 714), (636, 786), (620, 786)], WHITE, 0.75)
    # handle on right
    ring(795, 750, 26, 34, 12, TEAL)
    ring(795, 750, 14, 22, 6, TEAL_D, 0.5)
    # rim + coffee with crema ring
    ellipse(710, 722, 112, 34, CREAM)
    ellipse(710, 722, 104, 30, (107, 58, 30))
    ring(710, 722, 99, 27, 5, (150, 100, 60), 0.9)
    ellipse(695, 717, 34, 8, (170, 120, 70), 0.6)
    # latte art: big heart + leaf arcs + dots on coffee
    heart(710, 724, 44, (250, 246, 238))
    arc(645, 724, 40, 14, 2.6, 4.7, 5, (250, 246, 238), 0.95)
    arc(775, 724, 40, 14, -1.5, 0.6, 5, (250, 246, 238), 0.95)
    for dx, dy in [(635, 732), (785, 732), (660, 710), (760, 710)]:
        circle(dx, dy, 4, (250, 246, 238), 0.9)
    # steam curls rising from cup
    bezier((650, 690), (638, 655), (664, 630), (648, 600), 7, WHITE, 0.35)
    bezier((770, 690), (782, 655), (756, 630), (772, 600), 7, WHITE, 0.35)
    # coffee beans scattered near cup
    for bx, by in [(560, 790), (585, 805), (845, 795), (865, 812), (545, 815), (830, 825)]:
        ellipse(bx, by, 9, 6, (95, 60, 35))
        line(bx-7, by, bx+7, by, 2, (60, 35, 20), 0.8)
    # croissant on small plate
    ellipse(520, 808, 62, 12, CREAM)
    ellipse(520, 808, 50, 8, TEAL, 0.3)
    for i, (cx, cy, rx) in enumerate([(488, 795, 16), (504, 788, 18), (522, 785, 19), (540, 788, 18), (556, 795, 16)]):
        ellipse(cx, cy, rx, 13, (222, 170, 90))
        arc(cx, cy-4, rx*0.7, 6, 3.4, 6.0, 3, (180, 125, 55), 0.8)
    # spoon on saucer
    line(760, 822, 830, 812, 5, (205, 210, 215))
    ellipse(838, 811, 12, 7, (205, 210, 215))
    ellipse(838, 811, 8, 4, (235, 238, 240), 0.7)
    # soft shadow under saucer
    ellipse(705, 818, 140, 18, (60, 40, 25), 0.3)
    # sparkles around pour/cup
    sparkle(660, 690, 10, WHITE, 0.85)
    sparkle(752, 688, 9, WHITE, 0.8)
    sparkle(620, 760, 11, WHITE, 0.7)
    sparkle(790, 770, 9, WHITE, 0.7)
    sparkle(705, 660, 8, WHITE, 0.75)
    # warm vignette corners
    ellipse(0, 0, 260, 200, (120, 80, 40), 0.22)
    ellipse(1024, 0, 260, 200, (120, 80, 40), 0.22)
    ellipse(0, 1024, 300, 220, (90, 55, 30), 0.28)
    ellipse(1024, 1024, 300, 220, (90, 55, 30), 0.28)

if __name__ == '__main__':
    scene()
    rgb = downsample()
    try:
        os.makedirs('/output', exist_ok=True)
        path = '/output/entry.png'
        write_png(path, rgb)
    except OSError:
        path = './entry.png'
        write_png(path, rgb)
    print(path, os.path.getsize(path), 'bytes')
