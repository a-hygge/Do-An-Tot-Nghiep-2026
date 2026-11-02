"""Sinh 4 sơ đồ draw.io (.drawio) cho báo cáo. Bảng màu theo app: xanh ngọc, kem, hồng sen.

Mỗi sơ đồ thiết kế trên khung rộng khoảng 800 đơn vị với chữ 12–14: khi in vừa bề rộng trang (khoảng 15 cm) chữ còn 6,5–8 pt,
đủ đọc được (khung rộng 1200 thì chữ chỉ còn khoảng 4 pt).
"""
import html
import sys
from pathlib import Path

OUT = Path(sys.argv[1])
PRIMARY, TINT, LOTUS, TEXT, MUTED = "#3F8F7A", "#E3F3EA", "#EF8FA5", "#24443B", "#7E9E93"
SOFT_LOTUS = "#FDEBF0"
GREY = "#F2F5F4"
DANGER = "#C0566F"
WHITE = "#FFFFFF"


def val(text: str) -> str:
    """Văn bản -> giá trị thuộc tính draw.io: xuống dòng thành <br>, thoát ký tự đặc biệt."""
    inner = html.escape(text, quote=False).replace("\n", "<br>")
    return html.escape(inner, quote=True)


class Diagram:
    def __init__(self, width: int, height: int) -> None:
        self.w, self.h, self.cells, self.n = width, height, [], 1

    def _id(self) -> str:
        self.n += 1
        return f"c{self.n}"

    def _add(self, xml: str) -> None:
        self.cells.append(xml)

    def box(self, x, y, w, h, text, fill=TINT, stroke=PRIMARY, font=13, bold=False, dashed=False,
            rounded=True, valign="middle", align="center", extra="") -> str:
        cid = self._id()
        style = (
            f"rounded={1 if rounded else 0};whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};"
            f"fontColor={TEXT};fontSize={font};fontStyle={1 if bold else 0};arcSize=8;"
            f"verticalAlign={valign};align={align};strokeWidth=1.5;{'dashed=1;' if dashed else ''}{extra}"
        )
        self._add(
            f'<mxCell id="{cid}" value="{val(text)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        return cid

    def label(self, x, y, w, h, text, font=12, color=TEXT, bold=False, align="center") -> str:
        cid = self._id()
        style = (
            f"text;html=1;whiteSpace=wrap;align={align};verticalAlign=middle;fontSize={font};"
            f"fontColor={color};fontStyle={1 if bold else 0};"
        )
        self._add(
            f'<mxCell id="{cid}" value="{val(text)}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        return cid

    def edge(self, src, dst, text="", color=PRIMARY, dashed=False, both=False, font=12, points=None,
             exit_xy=None, entry_xy=None) -> str:
        cid = self._id()
        style = (
            f"edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;strokeColor={color};strokeWidth=1.8;fontSize={font};"
            f"fontColor={TEXT};labelBackgroundColor=#FFFFFF;endArrow=classic;endFill=1;"
            f"{'startArrow=classic;startFill=1;' if both else ''}{'dashed=1;' if dashed else ''}"
        )
        if exit_xy:
            style += f"exitX={exit_xy[0]};exitY={exit_xy[1]};exitDx=0;exitDy=0;"
        if entry_xy:
            style += f"entryX={entry_xy[0]};entryY={entry_xy[1]};entryDx=0;entryDy=0;"
        geo = '<mxGeometry relative="1" as="geometry">'
        if points:
            geo += '<Array as="points">' + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
        geo += "</mxGeometry>"
        self._add(
            f'<mxCell id="{cid}" value="{val(text)}" style="{style}" edge="1" parent="1" '
            f'source="{src}" target="{dst}">{geo}</mxCell>'
        )
        return cid

    def line(self, x1, y1, x2, y2, text="", color=PRIMARY, dashed=False, font=12, arrow=True) -> None:
        """Mũi tên thẳng theo toạ độ tuyệt đối (dùng cho sơ đồ tuần tự)."""
        cid = self._id()
        end = "endArrow=classic;endFill=1;" if arrow else "endArrow=none;"
        style = (
            f"html=1;strokeColor={color};strokeWidth=1.8;fontSize={font};fontColor={TEXT};"
            f"labelBackgroundColor=#FFFFFF;{end}{'dashed=1;' if dashed else ''}verticalAlign=bottom;"
        )
        self._add(
            f'<mxCell id="{cid}" value="{val(text)}" style="{style}" edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1}" y="{y1}" as="sourcePoint"/>'
            f'<mxPoint x="{x2}" y="{y2}" as="targetPoint"/></mxGeometry></mxCell>'
        )

    def table(self, x, y, title, cols, w=220, row=18) -> str:
        """Bảng CSDL: khung swimlane (đường nối gắn vào cả khung) + một ô văn bản bên trong."""
        h = 30 + row * len(cols) + 14
        cid = self._id()
        self._add(
            f'<mxCell id="{cid}" value="{val(title)}" style="swimlane;whiteSpace=wrap;html=1;fontStyle=1;fontSize=14;'
            f'startSize=30;fillColor={PRIMARY};fontColor=#FFFFFF;strokeColor={PRIMARY};swimlaneFillColor=#FFFFFF;'
            f'rounded=0;strokeWidth=1.5;" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        bid = self._id()
        self._add(
            f'<mxCell id="{bid}" value="{val(chr(10).join(cols))}" style="text;html=1;whiteSpace=wrap;align=left;'
            f'verticalAlign=top;fontSize=12;fontColor={TEXT};spacingLeft=8;spacingTop=4;" vertex="1" parent="{cid}">'
            f'<mxGeometry x="0" y="30" width="{w}" height="{h - 30}" as="geometry"/></mxCell>'
        )
        return cid

    def save(self, name: str) -> None:
        xml = (
            '<mxfile host="app.diagrams.net"><diagram name="d" id="d">'
            f'<mxGraphModel dx="{self.w}" dy="{self.h}" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" '
            f'arrows="1" fold="1" page="1" pageScale="1" pageWidth="{self.w}" pageHeight="{self.h}" math="0" shadow="0">'
            '<root><mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(self.cells) + "</root></mxGraphModel></diagram></mxfile>"
        )
        (OUT / f"{name}.drawio").write_text(xml, encoding="utf-8")


def architecture() -> None:
    d = Diagram(790, 540)
    # Điện thoại
    d.box(10, 20, 190, 470, "", fill=GREY, stroke=MUTED)
    d.label(10, 26, 190, 22, "Điện thoại Android", font=14, bold=True)
    d.label(10, 48, 190, 18, "ứng dụng Sen Việt", font=12, color=MUTED)
    d.box(20, 80, 170, 54, "Thu âm 16 kHz\nAudioRecord")
    d.box(20, 146, 170, 54, "Phát âm 24 kHz\nAudioTrack")
    a3 = d.box(20, 212, 170, 62, "Giao diện Compose\nnhân vật, transcript")
    d.box(20, 286, 170, 62, "Đăng nhập, lịch sử,\nhồ sơ xưng hô")
    d.box(20, 360, 170, 62, "Phiên đăng nhập\nJWT + refresh token", fill=WHITE)
    # EC2
    d.box(270, 20, 310, 500, "", fill=GREY, stroke=MUTED)
    d.label(270, 26, 310, 22, "Máy chủ EC2 Singapore", font=14, bold=True)
    d.label(270, 48, 310, 18, "Docker Compose", font=12, color=MUTED)
    cfd = d.box(285, 76, 280, 44, "cloudflared\n(Cloudflare Tunnel, HTTPS/WSS)", fill=SOFT_LOTUS, stroke=LOTUS, font=12)
    be = d.box(285, 140, 280, 250, "Backend FastAPI\n\n/ws/voice (voice_bridge)\n/auth, /me, /conversations\nghi nhớ, xưng hô, nhật ký JSON", fill=TINT, font=13)
    pg = d.box(285, 418, 130, 90, "PostgreSQL 16\ntài khoản,\nhội thoại, ghi nhớ", fill=WHITE, font=12)
    qd = d.box(435, 418, 130, 90, "Qdrant\nvietcue_qa_v1\n5.191 cặp hỏi đáp", fill=WHITE, font=12)
    # Dịch vụ ngoài
    d.box(630, 20, 150, 500, "", fill=WHITE, stroke=MUTED, dashed=True)
    d.label(630, 26, 150, 22, "Dịch vụ ngoài", font=14, bold=True)
    gl = d.box(640, 120, 130, 70, "Gemini Live\ngemini-3.8-live", fill=SOFT_LOTUS, stroke=LOTUS, font=12)
    ge = d.box(640, 205, 130, 60, "Gemini\nEmbedding", fill=SOFT_LOTUS, stroke=LOTUS, font=12)
    rs = d.box(640, 280, 130, 55, "Resend\n(email OTP)", fill=SOFT_LOTUS, stroke=LOTUS, font=12)
    gg = d.box(640, 350, 130, 55, "Google\n(xác minh ID)", fill=SOFT_LOTUS, stroke=LOTUS, font=12)

    def fy(cy: int) -> float:  # tỉ lệ độ cao trên cạnh phải của backend (y từ 140, cao 250)
        return round((cy - 140) / 250, 3)

    d.edge(a3, cfd, "", both=True, exit_xy=(1, 0.5), entry_xy=(0, 0.5), points=[(235, 243), (235, 98)])
    d.label(204, 150, 62, 34, "WSS\nHTTPS", font=12, bold=True)
    d.edge(cfd, be, "", both=True, exit_xy=(0.5, 1), entry_xy=(0.5, 0))
    d.edge(be, pg, "SQL", both=True, exit_xy=(0.25, 1), entry_xy=(0.5, 0))
    d.edge(be, qd, "top-5", both=True, exit_xy=(0.75, 1), entry_xy=(0.5, 0))
    d.edge(be, gl, "WSS", both=True, exit_xy=(1, fy(155)), entry_xy=(0, 0.5), points=[(600, 155)])
    d.edge(be, ge, "embedding", exit_xy=(1, fy(235)), entry_xy=(0, 0.5), points=[(600, 235)])
    d.edge(be, rs, "OTP", exit_xy=(1, fy(307)), entry_xy=(0, 0.5), points=[(600, 307)])
    d.edge(be, gg, "xác minh", exit_xy=(1, fy(377)), entry_xy=(0, 0.5), points=[(600, 377)])
    d.save("architecture")


def sequence() -> None:
    d = Diagram(780, 770)
    names = [("Ứng dụng\nAndroid", 80), ("Backend\nFastAPI", 275), ("Gemini\nLive", 480), ("Embedding +\nQdrant", 685)]
    for text, x in names:
        d.box(x - 62, 16, 124, 46, text, fill=TINT, bold=True, font=13)
        d.line(x, 62, x, 750, color=MUTED, dashed=True, arrow=False)
    app, be, gl, rq = (n[1] for n in names)
    y = 110
    steps = [
        (app, be, "1. âm thanh micro\nPCM 16 kHz, liên tục", PRIMARY, False),
        (be, gl, "2. chuyển tiếp âm thanh\n(send_realtime_input)", PRIMARY, False),
        (gl, be, "3. phiên âm lời nói\n+ ACTIVITY_END", PRIMARY, True),
        (gl, be, "4. tool_call:\nsearch_culture_kb(câu hỏi)", LOTUS, False),
        (be, app, "5. state: searching\n(nhân vật suy nghĩ)", PRIMARY, True),
        (be, rq, "6. embedding câu hỏi, truy vấn\ntop-5, ngưỡng 0,68", LOTUS, False),
        (rq, be, "7. các cặp hỏi đáp\nliên quan", LOTUS, True),
        (be, gl, "8. tool_response\n(kết quả hoặc rỗng)", LOTUS, False),
        (gl, be, "9. âm thanh trả lời 24 kHz\n+ phiên âm lời bot", PRIMARY, False),
        (be, app, "10. state: speaking,\nâm thanh, transcript", PRIMARY, False),
    ]
    for src, dst, text, color, dashed in steps:
        d.line(src, y, dst, y, text=text, color=color, dashed=dashed)
        y += 52
    d.box(app - 70, y - 2, 140, 52, "Phát qua loa,\nmiệng nhép theo âm lượng", fill=WHITE, font=12)
    y += 90
    d.line(gl, y, be, y, text="11. nếu người dùng nói chen:\ninterrupted", color=LOTUS)
    d.line(be, y + 54, app, y + 54, text="12. interrupted:\nxoá bộ đệm phát ngay", color=LOTUS)
    d.save("sequence")


def er() -> None:
    d = Diagram(800, 600)
    users = d.table(290, 10, "users", [
        "id (UUID, khoá chính)", "email (duy nhất)", "password_hash (có thể rỗng)", "display_name",
        "email_verified_at", "google_sub (duy nhất)", "birth_year, gender", "created_at"])
    otp = d.table(10, 10, "email_otps", [
        "id, user_id", "purpose (xác minh | đặt lại)", "code_hash (HMAC-SHA256)", "expires_at, attempts",
        "consumed_at, created_at"])
    rt = d.table(10, 210, "refresh_tokens", [
        "id, user_id", "token_hash (SHA-256)", "expires_at (30 ngày)", "revoked_at, replaced_by", "created_at"])
    mem = d.table(570, 10, "user_memories", [
        "id, user_id", "content (≤ 200 ký tự)", "created_at, updated_at"])
    conv = d.table(290, 290, "conversations", [
        "id, user_id", "started_at, ended_at", "end_reason", "title (≤ 60 ký tự)"])
    msg = d.table(290, 450, "messages", [
        "id, conversation_id", "role: user | bot", "text (không lưu âm thanh)", "created_at"])
    d.edge(otp, users, "n – 1", exit_xy=(1, 0.3), entry_xy=(0, 0.2))
    d.edge(rt, users, "n – 1", exit_xy=(1, 0.25), entry_xy=(0, 0.8), points=[(255, 243), (255, 160)])
    d.edge(mem, users, "n – 1", exit_xy=(0, 0.4), entry_xy=(1, 0.25))
    d.edge(conv, users, "n – 1", exit_xy=(0.5, 0), entry_xy=(0.5, 1))
    d.edge(msg, conv, "n – 1", exit_xy=(0.5, 0), entry_xy=(0.5, 1))
    d.label(560, 190, 230, 80, "Mọi khoá ngoại có ON DELETE CASCADE: xoá người dùng thì xoá toàn bộ dữ liệu của họ.", font=12, color=MUTED)
    d.save("er")


def states() -> None:
    d = Diagram(800, 480)
    idle = d.box(10, 170, 100, 56, "Idle\nchờ bấm micro", fill=GREY, stroke=MUTED, bold=True, font=12)
    con = d.box(180, 170, 120, 56, "Connecting\nmở WebSocket", bold=True, font=12)
    lis = d.box(360, 160, 175, 76, "Listening\nLắng nghe\n(Chào 2 giây đầu)", bold=True)
    sea = d.box(610, 40, 175, 64, "Searching\nSuy nghĩ", fill=SOFT_LOTUS, stroke=LOTUS, bold=True)
    spk = d.box(610, 290, 175, 76, "Speaking\nĐang nói\nmiệng nhép theo giọng", fill=TINT, bold=True, font=12)
    err = d.box(160, 360, 150, 76, "Error\nNgại ngùng\nnút Thử lại", fill=WHITE, stroke=DANGER, bold=True)
    hap = d.box(300, 20, 175, 64, "Vui mừng (2 giây)\nkhi lời có 'cảm ơn'…", fill=SOFT_LOTUS, stroke=LOTUS, font=12, dashed=True)
    d.box(380, 380, 200, 62, "Bấm dừng ở Listening,\nSearching hay Speaking\n→ về Idle", fill=WHITE, stroke=MUTED, font=12, dashed=True)
    d.edge(idle, con, "bấm micro", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    d.edge(con, lis, "kết nối", exit_xy=(1, 0.5), entry_xy=(0, 0.5))
    d.edge(lis, sea, "tool_call", exit_xy=(0.85, 0), entry_xy=(0, 0.5), points=[(509, 72)])
    d.edge(sea, spk, "có kết quả,\nbot nói", exit_xy=(0.5, 1), entry_xy=(0.5, 0))
    d.edge(lis, spk, "không tra cứu", exit_xy=(0.85, 1), entry_xy=(0, 0.5), points=[(509, 328)])
    d.edge(spk, lis, "hết lượt hoặc\nbị ngắt lời", exit_xy=(0, 0.15), entry_xy=(1, 0.8), points=[(572, 301), (572, 221)], dashed=True)
    d.edge(con, err, "lỗi kết nối", color=DANGER, exit_xy=(0.5, 1), entry_xy=(0.5, 0))
    d.edge(lis, err, "mất mạng", color=DANGER, exit_xy=(0.15, 1), entry_xy=(1, 0.3), points=[(386, 383)])
    d.edge(err, idle, "thử lại", exit_xy=(0, 0.5), entry_xy=(0.5, 1), points=[(55, 398)], dashed=True)
    d.edge(lis, hap, "", color=LOTUS, dashed=True, exit_xy=(0.5, 0), entry_xy=(0.5, 1))
    d.save("states")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    architecture()
    sequence()
    er()
    states()
    print("ok")
