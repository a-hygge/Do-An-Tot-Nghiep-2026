"""Re-layout Sen Viet chapter-5 UML figures (class x3, state, deployment).
Only layout changes: every label is copied from the original Visual Paradigm
images / puml sources. 1 drawing unit = 1 pt."""
import math
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyBboxPatch, Polygon, Circle, FancyArrowPatch

BLUE = '#7acff5'
FONT = 'Arial'
FS = 9          # body font (pt)
ROW = 13        # line height
PAD = 6


def tw(s, fs=FS, bold=False):
    return len(s) * fs * (0.60 if bold else 0.55)


class Fig:
    def __init__(self, W, H):
        self.W, self.H = W, H
        self.fig = plt.figure(figsize=(W / 72, H / 72))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, W); self.ax.set_ylim(0, H); self.ax.axis('off')

    def text(self, x, y, s, **kw):
        kw.setdefault('fontsize', FS); kw.setdefault('family', FONT)
        kw.setdefault('ha', 'center'); kw.setdefault('va', 'center')
        self.ax.text(x, y, s, zorder=kw.pop('zorder', 6), **kw)

    def save(self, out):
        self.fig.savefig(out, dpi=230, bbox_inches='tight', pad_inches=0.04, facecolor='white')
        plt.close(self.fig)

    # ---- lines -------------------------------------------------------------
    def line(self, pts, dashed=False, lw=0.8):
        xs, ys = zip(*pts)
        self.ax.plot(xs, ys, color='black', lw=lw, zorder=2,
                     linestyle=(0, (4, 3)) if dashed else '-')

    def arrow(self, pts, dashed=True, head='->'):
        self.line(pts, dashed)
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        L = math.hypot(x1 - x0, y1 - y0)
        s = (x1 - (x1 - x0) / L * 6, y1 - (y1 - y0) / L * 6)
        self.ax.add_patch(FancyArrowPatch(s, (x1, y1), arrowstyle=head, mutation_scale=11, lw=0.8,
                                          color='black', zorder=3, shrinkA=0, shrinkB=0))

    def diamond(self, tip, frm, size=9):
        """Filled composition diamond with its tip at `tip`, pointing away from `frm`."""
        (x, y), (fx, fy) = tip, frm
        L = math.hypot(fx - x, fy - y); ux, uy = (fx - x) / L, (fy - y) / L
        px, py = -uy, ux
        pts = [(x, y), (x + ux * size + px * size * 0.5, y + uy * size + py * size * 0.5),
               (x + ux * size * 2, y + uy * size * 2), (x + ux * size - px * size * 0.5, y + uy * size - py * size * 0.5)]
        self.ax.add_patch(Polygon(pts, closed=True, fc='black', ec='black', lw=0.8, zorder=3))
        return (x + ux * size * 2, y + uy * size * 2)


# ---------------------------------------------------------------- class boxes
class Cls:
    def __init__(self, name, stereo=None, attrs=(), ops=(), underline=False):
        self.name, self.stereo, self.attrs, self.ops, self.ul = name, stereo, list(attrs), list(ops), underline
        lines = [tw(name, bold=True)] + [tw(a) for a in self.attrs + self.ops]
        if stereo: lines.append(tw(f'<<{stereo}>>'))
        self.w = max(lines) + 2 * PAD
        self.hh = (2 if stereo else 1) * ROW + 4
        self.h = self.hh + (len(self.attrs) * ROW + 4 if self.attrs else 0) + (len(self.ops) * ROW + 4 if self.ops else 0)
        if not self.attrs and not self.ops: self.h += 8

    def place(self, x, y):           # centre
        self.x, self.y = x, y; return self

    # anchors
    @property
    def l(self): return self.x - self.w / 2
    @property
    def r(self): return self.x + self.w / 2
    @property
    def t(self): return self.y + self.h / 2
    @property
    def b(self): return self.y - self.h / 2

    def draw(self, F):
        ax = F.ax
        ax.add_patch(Rectangle((self.l, self.b), self.w, self.h, fc=BLUE, ec='black', lw=0.8, zorder=4))
        y = self.t - 2
        if self.stereo:
            F.text(self.x, y - ROW / 2, f'<<{self.stereo}>>'); y -= ROW
        F.text(self.x, y - ROW / 2, self.name, weight='bold')
        if self.ul:
            wn = tw(self.name, bold=True) * 0.93
            ax.plot([self.x - wn / 2, self.x + wn / 2], [y - ROW + 1.5] * 2, color='black', lw=0.6, zorder=6)
        y = self.t - self.hh
        for group in (self.attrs, self.ops):
            if not group: continue
            ax.plot([self.l, self.r], [y, y], color='black', lw=0.8, zorder=5)
            y -= 2
            for a in group:
                F.text(self.l + PAD - 2, y - ROW / 2, a, ha='left'); y -= ROW
            y -= 2


# ------------------------------------------------------------------ figures
def lop_thuc_the(out):
    ND = Cls('User', attrs=['-id', '-email', '-passwordHash', '-displayName', '-emailVerifiedAt',
                                 '-googleSub', '-birthYear', '-gender', '-createdAt'])
    OTP = Cls('EmailOtp', attrs=['-id', '-purpose', '-codeHash', '-expiresAt', '-attempts', '-consumedAt'])
    RT = Cls('RefreshToken', attrs=['-id', '-tokenHash', '-expiresAt', '-revokedAt', '-replacedBy'])
    GN = Cls('UserMemory', attrs=['-id', '-content', '-createdAt', '-updatedAt'])
    HT = Cls('Conversation', attrs=['-id', '-startedAt', '-endedAt', '-endReason', '-title'])
    TN = Cls('Message', attrs=['-id', '-role', '-text', '-createdAt'])
    G = 70
    wl = max(OTP.w, RT.w); wr = max(GN.w, HT.w)
    xl = 10 + wl / 2; xn = xl + wl / 2 + G + ND.w / 2
    xr = xn + ND.w / 2 + G + wr / 2; xt = xr + wr / 2 + G + TN.w / 2
    F = Fig(xt + TN.w / 2 + 10, 262)
    ND.place(xn, 125)
    OTP.place(xl, 200); RT.place(xl, 57)
    GN.place(xr, 200); HT.place(xr, 57); TN.place(xt, 57)
    for c in (ND, OTP, RT, GN, HT, TN): c.draw(F)

    def comp_elbow(side, dy, part, part_x):
        # diamond on Nguoi dung's left/right edge, orthogonal path to the part's facing edge
        sx = ND.l if side == 'L' else ND.r
        sgn = -1 if side == 'L' else 1
        y0 = ND.y + dy
        mx = (sx + part_x) / 2
        tip_end = F.diamond((sx, y0), (sx + sgn * 30, y0))
        F.line([tip_end, (mx, y0), (mx, part.y), (part_x, part.y)])
        F.text(sx + sgn * 26, y0 + 7, '1')
        F.text(part_x - sgn * 14, part.y + 7, '0..*')
    comp_elbow('L', 35, OTP, OTP.r)
    comp_elbow('L', -35, RT, RT.r)
    comp_elbow('R', 35, GN, GN.l)
    comp_elbow('R', -35, HT, HT.l)
    tip_end = F.diamond((HT.r, HT.y), (TN.l, TN.y))
    F.line([tip_end, (TN.l, TN.y)])
    F.text(HT.r + 22, HT.y + 7, '1'); F.text(TN.l - 14, TN.y + 7, '0..*')
    F.save(out)


def lop_may_chu(out):
    S = 'Service'
    VB = Cls('VoiceBridge', S, ops=['+runBridge(app, live, tools, sink)', '+uplink(app, live)', '+downlink(live, app)'], underline=True)
    GLS = Cls('GeminiLiveSession', S, ops=['+sendAudio(pcm)', '+sendText(text)', '+sendToolResponse(result)', '+events()'], underline=True)
    LC = Cls('LiveConfig', S, ops=['+buildLiveConfig(voice, instruction, webSearch)'], underline=True)
    KR = Cls('KnowledgeRetriever', S, attrs=['-topK', '-scoreThreshold', '-timeoutSeconds'], ops=['+search(query)'], underline=True)
    GE = Cls('GeminiEmbedder', S, ops=['+embedQuery(query)', '+embedDocument(item)'], underline=True)
    MS = Cls('MemoryService', S, ops=['+save(userId, content)', '+forget(userId, memoryId)', '+list(userId)'], underline=True)
    TR = Cls('TranscriptRecorder', S, ops=['+record(event)', '+flush()'], underline=True)
    PB = Cls('PromptBuilder', S, ops=['+buildSystemPrompt(name, memories, address, webSearch)'], underline=True)
    AD = Cls('Addressing', S, ops=['+addressFor(birthYear, gender, nowYear)'], underline=True)
    QA = Cls('QaItem', 'Entity', attrs=['-question', '-answer', '-category'], underline=True)
    F = Fig(1010, 520)
    yA, yB, yC, yD, yE = 455, 350, 235, 135, 45
    VB.place(500, yB); TR.place(500, yA); MS.place(200, yB); KR.place(760, yB)
    GE.place(760, yA + 5); QA.place(950, yB)
    GLS.place(500, yC); LC.place(500, yD)
    PB.place(LC.l - 60 - PB.w / 2, yD); AD.place(PB.x, yE)
    for c in (VB, GLS, LC, KR, GE, MS, TR, PB, AD, QA): c.draw(F)
    F.arrow([(VB.x, VB.t), (TR.x, TR.b)])
    F.arrow([(VB.l, VB.y), (MS.r, MS.y)])
    F.arrow([(VB.r, VB.y), (KR.l, VB.y)])
    F.arrow([(VB.x, VB.b), (GLS.x, GLS.t)])
    F.arrow([(GLS.x, GLS.b), (LC.x, LC.t)])
    F.arrow([(LC.l, LC.y), (PB.r, PB.y)])
    F.arrow([(PB.x, PB.b), (AD.x, AD.t)])
    F.arrow([(KR.x, KR.t), (GE.x, GE.b)])
    F.line([(KR.r, QA.y), (QA.l, QA.y)])
    F.save(out)


def lop_android(out):
    S = 'Service'
    VS = Cls('VoiceScreen', 'View', ops=['+render(state)'], underline=True)
    VVM = Cls('VoiceViewModel', 'ViewModel', attrs=['-state'], ops=['+start()', '+stop()', '+sendSuggestion(text)', '+retry()'], underline=True)
    VC = Cls('VoiceConnection', S, ops=['+connect(token)', '+sendAudio(pcm)', '+sendText(text)', '+close()'], underline=True)
    VA = Cls('VoiceAudio', S, ops=['+startRecording()', '+play(pcm)', '+flushPlayback()'], underline=True)
    SM = Cls('SessionManager', S, ops=['+signIn(email, password)', '+refresh()', '+signOut()'], underline=True)
    AR = Cls('AuthRepository', S, ops=['+register(form)', '+verifyEmail(email, code)', '+loginGoogle(idToken)', '+resetPassword(email, code, password)'], underline=True)
    TS = Cls('TokenStore', S, ops=['+save(tokens)', '+load()', '+clear()'], underline=True)
    HR = Cls('HistoryRepository', S, ops=['+list()', '+detail(id)', '+delete(id)'], underline=True)
    MA = Cls('MascotState', 'Entity', attrs=['-pose', '-mouthLevel'], underline=True)
    F = Fig(820, 540)
    VVM.place(330, 330); VC.place(330, 475); VA.place(120, VVM.t - VA.h / 2)
    SM.place(570, 330); TS.place(750, 330); AR.place(570, 190)
    VS.place(330, 175); HR.place(330, 55); MA.place(120, 175)
    for c in (VS, VVM, VC, VA, SM, AR, TS, HR, MA): c.draw(F)
    F.arrow([(VS.x, VS.t), (VVM.x, VVM.b)])
    F.arrow([(VVM.x, VVM.t), (VC.x, VC.b)])
    F.arrow([(VVM.l, VA.y), (VA.r, VA.y)])
    F.arrow([(VVM.r, SM.y), (SM.l, SM.y)])
    F.arrow([(SM.r, SM.y), (TS.l, SM.y)])
    F.arrow([(SM.x, SM.b), (AR.x, AR.t)])
    F.arrow([(VS.x, VS.b), (HR.x, HR.t)])
    ym = VVM.b + 18
    F.line([(VVM.l, ym), (MA.x, ym), (MA.x, MA.t)])
    F.save(out)


def may_trang_thai(out):
    F = Fig(560, 470)
    W, H = 92, 34
    LBL = {'Idle': 'Chờ', 'Connecting': 'Đang kết nối', 'Listening': 'Đang nghe',
           'Searching': 'Đang tra cứu', 'Speaking': 'Đang nói', 'Error': 'Lỗi'}
    P = {'Idle': (130, 380), 'Connecting': (130, 280), 'Listening': (380, 280),
         'Searching': (500, 165), 'Speaking': (380, 60), 'Error': (130, 60)}
    for n, (x, y) in P.items():
        F.ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle='round,pad=0,rounding_size=8',
                                      fc=BLUE, ec='black', lw=0.8, zorder=4))
        F.text(x, y, LBL[n], weight='bold')
    def L(n): return P[n][0] - W / 2
    def R(n): return P[n][0] + W / 2
    def T(n): return P[n][1] + H / 2
    def B(n): return P[n][1] - H / 2
    # initial state
    F.ax.add_patch(Circle((130, 450), 7, fc='black', zorder=4))
    F.arrow([(130, 443), (130, T('Idle'))], dashed=False)
    F.arrow([(130, B('Idle')), (130, T('Connecting'))], dashed=False)
    F.text(138, 330, 'bấm micro', ha='left', fontsize=8)
    F.arrow([(R('Connecting'), 280), (L('Listening'), 280)], dashed=False)
    F.text(255, 288, 'kết nối thành công', fontsize=8)
    F.arrow([(115, B('Connecting')), (115, T('Error'))], dashed=False)
    F.text(108, 170, 'lỗi kết nối', ha='right', fontsize=8)
    F.arrow([(145, T('Error')), (145, B('Connecting'))], dashed=False)
    F.text(152, 170, 'thử lại', ha='left', fontsize=8)
    F.arrow([(380, T('Listening')), (380, 380), (R('Idle'), 380)], dashed=False)
    F.text(255, 388, 'bấm dừng', fontsize=8)
    F.arrow([(R('Listening'), 285), (500, 285), (500, T('Searching'))], dashed=False)
    F.text(507, 230, 'yêu cầu tra cứu', ha='left', fontsize=8)
    F.arrow([(500, B('Searching')), (500, 60), (R('Speaking'), 60)], dashed=False)
    F.text(507, 105, 'có kết quả', ha='left', fontsize=8)
    F.arrow([(365, B('Listening')), (365, T('Speaking'))], dashed=False)
    F.text(358, 165, 'trợ lý bắt đầu nói', ha='right', fontsize=8)
    F.arrow([(395, T('Speaking')), (395, B('Listening'))], dashed=False)
    F.text(402, 165, 'hết lượt hoặc\nbị ngắt lời', ha='left', fontsize=8)
    F.arrow([(L('Speaking'), 60), (R('Error'), 60)], dashed=False)
    F.text(255, 50, 'lỗi hoặc mất kết nối', fontsize=8)
    F.save(out)


def trien_khai(out):
    F = Fig(900, 420)
    ax = F.ax
    D = 9  # 3-D depth

    def node(x0, y0, w, h, stereo, name=None, tx=None):
        ax.add_patch(Polygon([(x0, y0 + h), (x0 + D, y0 + h + D), (x0 + w + D, y0 + h + D), (x0 + w, y0 + h)],
                             fc=BLUE, ec='black', lw=0.8, zorder=1))
        ax.add_patch(Polygon([(x0 + w, y0), (x0 + w + D, y0 + D), (x0 + w + D, y0 + h + D), (x0 + w, y0 + h)],
                             fc=BLUE, ec='black', lw=0.8, zorder=1))
        ax.add_patch(Rectangle((x0, y0), w, h, fc=BLUE, ec='black', lw=0.8, zorder=1))
        cx = tx if tx is not None else x0 + w / 2
        F.text(cx, y0 + h - 9, f'<<{stereo}>>', fontsize=8)
        if name: F.text(cx, y0 + h - 21, name, fontsize=8, weight='bold')

    A = {}

    def art(key, x, y, name, w=None):
        w = w or max(tw(name, 8, True), tw('<<artifact>>', 8)) + 26
        h = 32
        ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc=BLUE, ec='black', lw=0.8, zorder=4))
        F.text(x, y + 7, '<<artifact>>', fontsize=8)
        F.text(x, y - 7, name, fontsize=8, weight='bold')
        ix, iy = x + w / 2 - 12, y + h / 2 - 12   # document icon
        ax.add_patch(Polygon([(ix, iy), (ix + 7, iy), (ix + 7, iy + 6), (ix + 5, iy + 8), (ix, iy + 8)],
                             fc='white', ec='black', lw=0.6, zorder=5))
        A[key] = (x, y, w, h)

    def l(k): x, y, w, h = A[k]; return x - w / 2
    def r(k): x, y, w, h = A[k]; return x + w / 2
    def t(k): x, y, w, h = A[k]; return y + h / 2
    def b(k): x, y, w, h = A[k]; return y - h / 2

    yTop = 360
    node(15, 325, 130, 66, 'device', 'Thiết bị Android'); art('APP', 80, 346, 'Ứng dụng Sen Việt')
    node(230, 325, 130, 66, 'dịch vụ ngoài', 'Cloudflare'); art('TUN', 295, 346, 'Cloudflare Tunnel')
    node(510, 325, 150, 66, 'dịch vụ ngoài', 'Dịch vụ email'); art('RS', 585, 346, 'Resend')
    node(20, 20, 640, 270, 'device', 'Máy chủ EC2 Singapore', tx=440)
    node(700, 20, 180, 270, 'dịch vụ ngoài', 'Dịch vụ Google')
    yA, yB, yC = 220, 140, 60
    art('CFD', 295, yA, 'cloudflared'); art('BE', 585, yA, 'Máy chủ FastAPI')
    art('QD', 295, yB, 'Qdrant'); art('PG', 585, yB - 40, 'PostgreSQL 16')
    art('IDX', 295, yC, 'Chương trình lập chỉ mục')
    art('GE', 790, yA, 'Gemini Embedding'); art('GL', 790, yB, 'Gemini Live'); art('GS', 790, yC, 'Google Search')
    F.arrow([(r('APP'), 346), (l('TUN'), 346)])
    F.text((r('APP') + l('TUN')) / 2, 354, 'HTTPS và WSS', fontsize=8)
    F.arrow([(295, b('TUN')), (295, t('CFD'))])
    F.arrow([(r('CFD'), yA), (l('BE'), yA)])
    F.arrow([(585, t('BE')), (585, b('RS'))])
    F.arrow([(585, b('BE')), (585, t('PG'))])
    F.arrow([(l('BE') + 20, b('BE')), (l('BE') + 20, yB), (r('QD'), yB)])
    F.arrow([(295, t('IDX')), (295, b('QD'))])
    F.arrow([(r('BE'), yA), (l('GE'), yA)])
    F.arrow([(r('BE') - 15, b('BE')), (r('BE') - 15, yB), (l('GL'), yB)])
    F.arrow([(790, b('GL')), (790, t('GS'))])
    F.save(out)


if __name__ == '__main__':
    od = sys.argv[1]
    lop_thuc_the(od + '/lop_thuc_the.png')
    lop_may_chu(od + '/lop_may_chu.png')
    lop_android(od + '/lop_android.png')
    may_trang_thai(od + '/may_trang_thai.png')
    trien_khai(od + '/trien_khai.png')
