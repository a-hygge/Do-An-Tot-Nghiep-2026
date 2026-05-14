"""Redraw the two Sen Viet use case diagrams (h01, h02) with aligned lines.
Content follows h01_usecase_tong_quan.puml and h02_usecase_tai_khoan.puml."""
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Ellipse, Rectangle, Circle, FancyArrowPatch

BLUE = '#7acff5'
FONT = 'Arial'
FS = 10
EW, EH = 150, 50          # ellipse size (px units)


def actor(ax, x, y, name):
    """Stick figure centred at x, feet at y-30; label below."""
    ax.add_patch(Circle((x, y + 30), 9, fc=BLUE, ec='black', lw=1, zorder=5))
    ax.plot([x, x], [y + 21, y - 8], 'k', lw=1, zorder=5)
    ax.plot([x - 16, x + 16], [y + 12, y + 12], 'k', lw=1, zorder=5)
    ax.plot([x, x - 13], [y - 8, y - 30], 'k', lw=1, zorder=5)
    ax.plot([x, x + 13], [y - 8, y - 30], 'k', lw=1, zorder=5)
    ax.text(x, y - 38, name, ha='center', va='top', fontsize=FS, family=FONT, zorder=5)


def usecase(ax, x, y, text):
    ax.add_patch(Ellipse((x, y), EW, EH, fc=BLUE, ec='black', lw=1, zorder=4))
    ax.text(x, y, text, ha='center', va='center', fontsize=FS, family=FONT, zorder=6)


def edge_pt(uc, toward):
    """Point on ellipse boundary of uc=(x,y) in direction of toward=(x,y)."""
    import math
    (x, y), (tx, ty) = uc, toward
    dx, dy = tx - x, ty - y
    a, b = EW / 2, EH / 2
    t = 1 / math.sqrt((dx / a) ** 2 + (dy / b) ** 2)
    return x + dx * t, y + dy * t


def assoc(ax, actor_xy, uc_xy):
    ax_, ay = actor_xy
    p = (ax_, ay + 5)
    q = edge_pt(uc_xy, p)
    # shorten at actor side so the line starts beside the figure
    side = 22 if q[0] > ax_ else -22
    ax.plot([ax_ + side, q[0]], [ay + 5, q[1]], 'k', lw=1, zorder=3)


def dep(ax, src, dst, label, label_side='right'):
    """Dashed arrow src -> dst (include/extend) with label."""
    p = edge_pt(src, dst)
    q = edge_pt(dst, src)
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle='->', mutation_scale=14, lw=1,
                                 linestyle=(0, (4, 3)), color='black', zorder=3))
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    if label_side == 'perp':
        import math
        dx, dy = q[0] - p[0], q[1] - p[1]
        L = math.hypot(dx, dy); nx, ny = -dy / L, dx / L
        if ny < 0: nx, ny = -nx, -ny
        ax.text(mx + nx * 16, my + ny * 16, label, ha='center', va='center', fontsize=FS - 1, family=FONT)
        return
    if label_side == 'right':
        ax.text(mx + 8, my, label, ha='left', va='center', fontsize=FS - 1, family=FONT)
    else:
        ax.text(mx, my + 6, label, ha='center', va='bottom', fontsize=FS - 1, family=FONT)


def frame(ax, x0, y0, x1, y1, title):
    ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc=BLUE, ec='black', lw=1, zorder=1))
    ax.text((x0 + x1) / 2, y1 - 8, title, ha='center', va='top', fontsize=FS, family=FONT, zorder=2)


def finish(fig, ax, W, H, out, y0=0):
    ax.set_xlim(0, W); ax.set_ylim(y0, H); ax.set_aspect('equal'); ax.axis('off')
    fig.savefig(out, dpi=200, bbox_inches='tight', pad_inches=0.08, facecolor='white')
    plt.close(fig)


def fig_tong_quan(out):
    W, H = 640, 560
    fig = plt.figure(figsize=(W / 100, H / 100)); ax = fig.add_axes([0, 0, 1, 1])
    cx = 320
    rows = [480, 410, 340, 250, 180, 110]
    frame(ax, 210, 60, 430, 530, 'Sen Việt')
    U = {}
    for key, y, t in [('U4', rows[0], 'Trò chuyện giọng nói'), ('U5', rows[1], 'Xem lịch sử hội thoại'),
                      ('U6', rows[2], 'Quản lý hồ sơ'), ('U2', rows[3], 'Đăng nhập'),
                      ('U1', rows[4], 'Đăng ký tài khoản'), ('U3', rows[5], 'Đặt lại mật khẩu')]:
        U[key] = (cx, y); usecase(ax, cx, y, t)
    ND = (80, rows[1]); K = (80, rows[4])
    GL = (560, rows[0]); GS = (560, 370); GG = (560, rows[3]); EM = (560, (rows[4] + rows[5]) / 2)
    actor(ax, *ND, 'Người dùng'); actor(ax, *K, 'Khách')
    actor(ax, *GL, 'Gemini Live'); actor(ax, *GS, 'Google Search'); actor(ax, *GG, 'Google'); actor(ax, *EM, 'Dịch vụ email')
    for u in ['U4', 'U5', 'U6']: assoc(ax, ND, U[u])
    for u in ['U2', 'U1', 'U3']: assoc(ax, K, U[u])
    assoc(ax, GL, U['U4']); assoc(ax, GS, U['U4']); assoc(ax, GG, U['U2'])
    assoc(ax, EM, U['U1']); assoc(ax, EM, U['U3'])
    finish(fig, ax, W, H, out, y0=45)


def fig_tai_khoan(out):
    W, H = 840, 700
    fig = plt.figure(figsize=(W / 100, H / 100)); ax = fig.add_axes([0, 0, 1, 1])
    cx, cx2 = 360, 590
    r = [620, 550, 480, 400, 320, 240, 150]
    frame(ax, 250, 100, 690, 670, 'Quản lý tài khoản')
    U = {'U4': (cx, r[0]), 'U5': (cx, r[1]), 'U6': (cx, r[2]), 'U7': (cx, r[3]),
         'U1': (cx, r[4]), 'U2': (cx, r[5]), 'U3': (cx2, r[5]), 'U8': (cx, r[6])}
    T = {'U4': 'Đăng nhập\nbằng email', 'U5': 'Đăng nhập\nbằng Google', 'U6': 'Quên mật khẩu',
         'U7': 'Đặt lại mật khẩu', 'U1': 'Đăng ký\nbằng email', 'U2': 'Xác minh email\nbằng OTP',
         'U3': 'Gửi lại mã OTP', 'U8': 'Đăng xuất'}
    for k, (x, y) in U.items(): usecase(ax, x, y, T[k])
    K = (70, (r[0] + r[4]) / 2); ND = (70, r[6])
    GG = (790, r[1]); EM = (790, r[3])
    actor(ax, *K, 'Khách'); actor(ax, *ND, 'Người dùng')
    actor(ax, *GG, 'Google'); actor(ax, *EM, 'Dịch vụ email')
    for u in ['U4', 'U5', 'U6', 'U1']: assoc(ax, K, U[u])
    assoc(ax, ND, U['U8'])
    assoc(ax, GG, U['U5'])
    assoc(ax, EM, U['U6']); assoc(ax, EM, U['U1'])
    dep(ax, U['U6'], U['U7'], 'include')
    dep(ax, U['U1'], U['U2'], 'include')
    dep(ax, U['U3'], U['U2'], 'extend', label_side='top')
    finish(fig, ax, W, H, out, y0=85)


def fig_tro_chuyen(out):
    W, H = 900, 560
    fig = plt.figure(figsize=(W / 100, H / 100)); ax = fig.add_axes([0, 0, 1, 1])
    cx, cx2 = 330, 600
    r = [470, 380, 270, 160]
    frame(ax, 220, 115, 700, 530, 'Trò chuyện giọng nói')
    U = {'U5': (cx, r[0]), 'U6': (cx, r[1]), 'U1': (cx, r[2]),
         'U2': (cx2, r[1]), 'U3': (cx2, r[2]), 'U4': (cx2, r[3])}
    T = {'U5': 'Ngắt lời trợ lý', 'U6': 'Chọn câu hỏi gợi ý', 'U1': 'Trò chuyện\ngiọng nói',
         'U2': 'Tra cứu\ncơ sở tri thức', 'U3': 'Tìm kiếm web', 'U4': 'Ghi nhớ thông tin\ncá nhân'}
    for k, (x, y) in U.items(): usecase(ax, x, y, T[k])
    ND = (80, r[1]); GS = (820, r[2]); GL = (cx, 30)
    actor(ax, *ND, 'Người dùng'); actor(ax, *GS, 'Google Search')
    for u in ['U5', 'U6', 'U1']: assoc(ax, ND, U[u])
    assoc(ax, GS, U['U3'])
    # Gemini Live below the frame, vertical line to U1
    ax.add_patch(Circle((GL[0], GL[1] + 30), 9, fc=BLUE, ec='black', lw=1, zorder=5))
    ax.plot([GL[0], GL[0]], [GL[1] + 21, GL[1] - 8], 'k', lw=1, zorder=5)
    ax.plot([GL[0] - 16, GL[0] + 16], [GL[1] + 12, GL[1] + 12], 'k', lw=1, zorder=5)
    ax.plot([GL[0], GL[0] - 13], [GL[1] - 8, GL[1] - 30], 'k', lw=1, zorder=5)
    ax.plot([GL[0], GL[0] + 13], [GL[1] - 8, GL[1] - 30], 'k', lw=1, zorder=5)
    ax.text(GL[0] + 22, GL[1], 'Gemini Live', ha='left', va='center', fontsize=FS, family=FONT)
    ax.plot([cx, cx], [GL[1] + 39, r[2] - EH / 2], 'k', lw=1, zorder=3)
    dep(ax, U['U1'], U['U2'], 'include', label_side='perp')
    dep(ax, U['U3'], U['U1'], 'extend', label_side='top')
    dep(ax, U['U4'], U['U1'], 'extend', label_side='perp')
    finish(fig, ax, W, H, out, y0=-10)


def fig_lich_su(out):
    W, H = 760, 480
    fig = plt.figure(figsize=(W / 100, H / 100)); ax = fig.add_axes([0, 0, 1, 1])
    cx, cx2 = 330, 590
    r = [390, 300, 210, 120]
    frame(ax, 220, 60, 690, 450, 'Lịch sử và hồ sơ')
    U = {'U4': (cx, r[0]), 'U5': (cx, r[1]), 'U1': (cx, r[2]), 'U3': (cx, r[3]),
         'U6': (cx2, r[0]), 'U2': (cx2, r[2])}
    T = {'U4': 'Xem thông tin\ntài khoản', 'U5': 'Hoàn thiện hồ sơ', 'U1': 'Xem danh sách\nlịch sử',
         'U3': 'Xóa hội thoại', 'U6': 'Sửa cách xưng hô', 'U2': 'Xem chi tiết\nhội thoại'}
    for k, (x, y) in U.items(): usecase(ax, x, y, T[k])
    ND = (80, (r[1] + r[2]) / 2)
    actor(ax, *ND, 'Người dùng')
    for u in ['U4', 'U5', 'U1', 'U3']: assoc(ax, ND, U[u])
    dep(ax, U['U6'], U['U4'], 'extend', label_side='top')
    dep(ax, U['U2'], U['U1'], 'extend', label_side='top')
    finish(fig, ax, W, H, out, y0=40)


if __name__ == '__main__':
    od = sys.argv[1]
    fig_tong_quan(od + '/uc_tong_quan.png')
    fig_tai_khoan(od + '/uc_tai_khoan.png')
    fig_tro_chuyen(od + '/uc_tro_chuyen.png')
    fig_lich_su(od + '/uc_lich_su.png')
