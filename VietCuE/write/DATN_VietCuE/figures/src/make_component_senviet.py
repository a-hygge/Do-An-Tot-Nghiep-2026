"""Redraw Sen Viet component diagram (k01_component_kien_truc.puml) with
orthogonal, non-crossing dependency lines. Labels copied from the original."""
import sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, FancyArrowPatch

BLUE = '#7acff5'
FONT = 'Arial'
BW, BH = 190, 64

# name, stereotype, centre (x, y)  -- y grows upward
N = {
    'APP': ('Ứng dụng Android', 'Client', (450, 700)),
    'CF': ('Cloudflare Tunnel', 'Proxy', (450, 600)),
    'API': ('Máy chủ FastAPI', 'Server', (450, 500)),
    'VB': ('Cầu nối giọng', 'Module', (200, 380)),
    'HM': ('Lịch sử và ghi nhớ', 'Module', (450, 380)),
    'AU': ('Xác thực', 'Module', (700, 380)),
    'EM': ('Dịch vụ email', 'External', (940, 380)),
    'GL': ('Gemini Live', 'External', (95, 260)),
    'RT': ('Truy xuất knowledge base', 'Module', (320, 260)),
    'PG': ('PostgreSQL', 'Database', (560, 260)),
    'GI': ('Google Sign-In', 'External', (800, 260)),
    'GS': ('Google Search', 'External', (95, 140)),
    'GE': ('Gemini Embedding', 'External', (320, 140)),
    'QD': ('Qdrant', 'Database', (540, 140)),
}


def box(ax, key):
    name, st, (x, y) = N[key]
    ax.add_patch(Rectangle((x - BW / 2, y - BH / 2), BW, BH, fc=BLUE, ec='black', lw=0.9, zorder=3))
    ax.text(x, y + 17, '<<component>>', ha='center', va='center', fontsize=8.5, family=FONT, zorder=4)
    ax.text(x, y + 3, f'<<{st}>>', ha='center', va='center', fontsize=8.5, family=FONT, zorder=4)
    ax.text(x, y - 14, name, ha='center', va='center', fontsize=8.5, family=FONT, weight='bold', zorder=4)
    # UML component icon, top-right corner
    ix, iy = x + BW / 2 - 16, y + BH / 2 - 16
    ax.add_patch(Rectangle((ix, iy), 9, 11, fc=BLUE, ec='black', lw=0.7, zorder=4))
    for dy in (2, 6):
        ax.add_patch(Rectangle((ix - 3, iy + dy), 6, 2.5, fc=BLUE, ec='black', lw=0.7, zorder=5))


def top(k, dx=0):
    x, y = N[k][2]; return (x + dx, y + BH / 2)


def bot(k, dx=0):
    x, y = N[k][2]; return (x + dx, y - BH / 2)


def left(k):
    x, y = N[k][2]; return (x - BW / 2, y)


def right(k):
    x, y = N[k][2]; return (x + BW / 2, y)


def dep(ax, pts):
    """Dashed polyline with open arrow on the last segment."""
    xs, ys = zip(*pts)
    ax.plot(xs[:-1] + (xs[-1],), ys[:-1] + (ys[-1],), color='black', lw=0.9,
            linestyle=(0, (4, 3)), zorder=2)
    import math
    (x0, y0), (x1, y1) = pts[-2], pts[-1]
    L = math.hypot(x1 - x0, y1 - y0)
    start = (x1 - (x1 - x0) / L * 6, y1 - (y1 - y0) / L * 6)
    ax.add_patch(FancyArrowPatch(start, pts[-1], arrowstyle='->', mutation_scale=12, lw=0.9,
                                 color='black', zorder=2, shrinkA=0, shrinkB=0))


def main(out):
    fig = plt.figure(figsize=(10.4, 6.6)); ax = fig.add_axes([0, 0, 1, 1])
    for k in N: box(ax, k)
    yb = 440  # bus level between API and modules
    dep(ax, [bot('APP'), top('CF')])
    dep(ax, [bot('CF'), top('API')])
    dep(ax, [bot('API'), top('HM')])
    dep(ax, [bot('API', -50), (400, yb), (200, yb), top('VB')])
    dep(ax, [bot('API', 50), (500, yb), (700, yb), top('AU')])
    dep(ax, [right('VB'), left('HM')])
    dep(ax, [right('AU'), left('EM')])
    dep(ax, [bot('VB', -50), top('GL', 55)])
    dep(ax, [bot('VB', 60), top('RT', -60)])
    dep(ax, [bot('GL'), top('GS')])
    dep(ax, [bot('RT'), top('GE')])
    dep(ax, [bot('RT', 70), (390, 200), (540, 200), top('QD')])
    dep(ax, [bot('HM', 50), top('PG', -60)])
    dep(ax, [bot('AU', -75), top('PG', 65)])
    dep(ax, [bot('AU', 60), top('GI', -40)])
    ax.set_xlim(-5, 1045); ax.set_ylim(95, 740); ax.set_aspect('equal'); ax.axis('off')
    fig.savefig(out, dpi=220, bbox_inches='tight', pad_inches=0.05, facecolor='white')


if __name__ == '__main__':
    main(sys.argv[1])
