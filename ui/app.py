"""Phase 5 demo UI — `docs/bao-cao-ky-thuat.md` mục 8.2. A standalone
Streamlit app calling `serving` over plain HTTP; not part of the business
pipeline, shares no code/image with `serving/` (see
`docs/modules/phase-5-serving.md`) — can be deleted entirely without
affecting anything else.
"""

from __future__ import annotations

import html
import os

import requests
import streamlit as st

SERVING_BASE_URL = os.environ.get("SERVING_BASE_URL", "http://localhost:8000")
GRID_COLUMNS = 3

st.set_page_config(page_title="Recommendation demo", page_icon="🎮", layout="wide")

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Source+Serif+4:opsz,wght@8..60,500;8..60,600&family=Inter:wght@400;500;600&display=swap');
    :root {
        --paper: #f5f4ee; --surface: #ffffff; --surface-2: #faf9f5; --ink: #1f1e1d; --ink-soft: #6b6a63;
        --accent: #c96442; --accent-deep: #ae5133; --accent-soft: rgba(201,100,66,.12);
        --sage: #5f7d5a; --sage-soft: rgba(95,125,90,.12); --line: #e6e3d8; --side: #efede4;
        --display: 'Source Serif 4', Georgia, serif;
    }
    html, body, [class*="st-"], .stMarkdown {font-family: 'Inter', 'Segoe UI', sans-serif;}
    [data-testid="stIconMaterial"], [class*="material-symbols"], [class*="material-icons"] {
        font-family: 'Material Symbols Rounded', 'Material Icons' !important;
    }
    #MainMenu, footer, [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"] {visibility: hidden;}
    header[data-testid="stHeader"] {background: transparent;}
    .block-container {padding-top: 2.5rem; max-width: 1240px;}

    /* ---- sidebar ---- */
    section[data-testid="stSidebar"] > div {background: var(--side);}
    section[data-testid="stSidebar"] {border-right: 1px solid var(--line);}
    [data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {padding-top: 1.5rem;}
    .brand {display: flex; align-items: center; gap: 10px; margin-bottom: 1.8rem;}
    .brand .mark {width: 32px; height: 32px; border-radius: 8px; background: var(--accent);
                  display: grid; place-items: center; font-family: var(--display); font-weight: 600;
                  color: #fff; font-size: 1.05rem;}
    .brand .name {font-family: var(--display); font-weight: 600; font-size: 1.1rem; color: var(--ink); line-height: 1.1;}
    .brand .tag {font-size: .74rem; color: var(--ink-soft);}
    .side-label {font-size: .78rem; color: var(--ink-soft); margin: 0 0 .5rem;}
    .profile {display: flex; align-items: center; gap: 12px; padding: 12px; margin-bottom: .75rem;
              background: var(--surface); border: 1px solid var(--line); border-radius: 12px;}
    .avatar {width: 40px; height: 40px; border-radius: 50%; display: grid; place-items: center;
             font-family: var(--display); font-weight: 600; color: #fff; font-size: .95rem; flex: none;}
    .profile .pid {font-weight: 600; color: var(--ink); font-size: .95rem; line-height: 1.2;}
    .profile .pmeta {font-size: .72rem; color: var(--ink-soft);}
    [data-testid="stSidebar"] [data-baseweb="select"] > div {
        background: var(--surface); border: 1px solid var(--line); border-radius: 10px; transition: border-color .15s;
    }
    [data-testid="stSidebar"] [data-baseweb="select"] > div:hover,
    [data-testid="stSidebar"] [data-baseweb="select"] > div:focus-within {border-color: var(--accent);}
    .stat {margin-top: 1.25rem; padding: 14px; background: var(--surface);
           border: 1px solid var(--line); border-radius: 12px;}
    .stat .k {font-size: .74rem; color: var(--ink-soft); margin-bottom: 6px;}
    .pill {display: inline-flex; align-items: center; gap: 7px; padding: 3px 11px; border-radius: 999px;
           font-size: .78rem; font-weight: 600;}
    .pill::before {content: ""; width: 7px; height: 7px; border-radius: 50%; background: currentColor;}
    .pill.model {background: var(--sage-soft); color: var(--sage);}
    .pill.fallback {background: var(--accent-soft); color: var(--accent-deep);}
    .stat .d {font-size: .8rem; color: var(--ink-soft); margin-top: 8px; line-height: 1.45;}

    /* ---- trang chính ---- */
    .masthead {display: flex; align-items: baseline; justify-content: space-between;
               gap: 1rem; flex-wrap: wrap; margin-bottom: 1.5rem; padding-bottom: 1rem;
               border-bottom: 1px solid var(--line);}
    .masthead h1 {font-family: var(--display); font-weight: 500; font-size: 2.4rem;
                  letter-spacing: -.02em; line-height: 1.1; margin: 0; padding: 0; color: var(--ink);}
    .masthead .who {color: var(--ink-soft); font-size: .95rem;}
    .masthead .who b {color: var(--ink); font-weight: 600;}

    [data-testid="stMain"] [data-baseweb="input"] {background: var(--surface); border: 1px solid var(--line);
        border-radius: 12px;}
    [data-testid="stMain"] [data-baseweb="input"]:focus-within {border-color: var(--accent);}
    [data-testid="stMain"] input {color: var(--ink);}
    [data-testid="stMain"] input::placeholder {color: #9a988f;}

    [class*="st-key-card-"] {
        background: var(--surface); border: 1px solid var(--line) !important; border-radius: 14px;
        transition: border-color .2s, box-shadow .2s;
    }
    [class*="st-key-card-"]:hover {border-color: #d9c4b6 !important; box-shadow: 0 6px 20px rgba(31,30,29,.06);}

    .thumb {position: relative; aspect-ratio: 4 / 5; display: flex; align-items: center;
            justify-content: center; background: var(--surface-2); border-radius: 10px;
            overflow: hidden; padding: 38px 14px 14px;}
    .thumb img {max-width: 100%; max-height: 100%; object-fit: contain; mix-blend-mode: multiply;}
    .rank {position: absolute; left: 12px; top: 6px; font-family: var(--display); font-weight: 500;
           font-size: 2.1rem; line-height: 1; color: var(--accent);}
    .title {font-family: var(--display); font-weight: 600; font-size: 1.02rem; line-height: 1.3;
            color: var(--ink); margin: .8rem 0 .3rem; display: -webkit-box;
            -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 2.6em;}
    .cat {font-size: .78rem; color: var(--ink-soft); margin-bottom: .5rem;
          white-space: nowrap; overflow: hidden; text-overflow: ellipsis;}
    .price {font-weight: 600; font-size: 1.15rem; color: var(--ink);}
    .bar {height: 4px; background: var(--accent-soft); border-radius: 999px; margin: .6rem 0 .25rem;}
    .bar i {display: block; height: 100%; background: var(--accent); border-radius: 999px;}
    .bar-label {font-size: .72rem; color: var(--ink-soft); margin-bottom: .6rem;}

    .feature .title {font-size: 1.85rem; font-weight: 500; line-height: 1.15; min-height: 0;
                     -webkit-line-clamp: 3; margin-top: .2rem; letter-spacing: -.01em;}
    .feature .thumb {padding-top: 70px;}
    .feature .rank {font-size: 3.6rem; top: 4px; left: 16px;}
    .feature .price {font-size: 1.6rem;}
    .feature .cat {font-size: .9rem;}
    .pick-note {font-size: .9rem; color: var(--ink-soft); margin: .3rem 0 1rem; max-width: 36ch;
                font-family: var(--display); font-style: italic;}

    [class*="st-key-card-"] button[data-testid="stBaseButton-secondary"] {
        border-radius: 10px; border: 0 !important;
        background: var(--accent) !important; color: #fff !important;
        font-weight: 500; transition: background .15s;
    }
    [class*="st-key-card-"] button[data-testid="stBaseButton-secondary"] p {color: inherit !important;}
    [class*="st-key-card-"] button[data-testid="stBaseButton-secondary"]:hover {background: var(--accent-deep) !important;}

    .panel-title {font-family: var(--display); font-weight: 600; font-size: 1.15rem;
                  color: var(--ink); margin: 0 0 .75rem;}
    .hist-row {display: flex; gap: 10px; align-items: center; background: var(--surface);
               border-radius: 12px; padding: 8px; margin-bottom: 8px; border: 1px solid var(--line);}
    .hist-row.session {border-color: rgba(201,100,66,.45); background: var(--accent-soft);}
    .hist-row img {width: 44px; height: 44px; object-fit: contain; flex: none; mix-blend-mode: multiply;
                   background: var(--surface-2); border-radius: 8px; padding: 3px;}
    .hist-title {font-size: .8rem; font-weight: 500; line-height: 1.3; color: var(--ink); display: -webkit-box;
                 -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;}
    .hist-meta {font-size: .72rem; color: var(--ink-soft);}
    .hist-meta span + span {margin-left: .6em;}

    @media (prefers-reduced-motion: reduce) {
        [class*="st-key-card-"], .stButton button {transition: none;}
    }
    </style>
    """,
    unsafe_allow_html=True,
)


def fetch_users() -> list[dict]:
    response = requests.get(f"{SERVING_BASE_URL}/users", timeout=10)
    response.raise_for_status()
    return response.json()["users"]


def fetch_homepage(user_id: str) -> dict:
    response = requests.get(
        f"{SERVING_BASE_URL}/recommend/homepage", params={"user_id": user_id}, timeout=10
    )
    response.raise_for_status()
    return response.json()


def send_interact(user_id: str, item_id: str) -> None:
    response = requests.post(
        f"{SERVING_BASE_URL}/interact",
        json={"user_id": user_id, "item_id": item_id, "event_type": "purchase"},
        timeout=10,
    )
    response.raise_for_status()


def fetch_history(user_id: str) -> list[dict]:
    try:
        response = requests.get(f"{SERVING_BASE_URL}/users/{user_id}/history", timeout=10)
        response.raise_for_status()
        return response.json()["items"]
    except requests.RequestException:
        return []


def render_history_row(entry: dict) -> str:
    _, price = split_description(entry.get("description"))
    title = html.escape(entry.get("title") or entry["product_id"])
    image = (
        f'<img src="{html.escape(entry["image_url"], quote=True)}" loading="lazy">'
        if entry.get("image_url")
        else '<span style="width:44px;text-align:center">🎮</span>'
    )
    when = "phiên này" if entry["source"] == "session" else (entry.get("event_time") or "")[:10]
    meta = "".join(f"<span>{html.escape(part)}</span>" for part in (price, when) if part)
    css = "hist-row session" if entry["source"] == "session" else "hist-row"
    return (
        f'<div class="{css}">{image}<div><div class="hist-title" title="{title}">{title}</div>'
        f'<div class="hist-meta">{meta}</div></div></div>'
    )


def short_id(user_id: str) -> str:
    return user_id if len(user_id) <= 14 else f"{user_id[:6]}…{user_id[-4:]}"


def split_description(description: str | None) -> tuple[str, str]:
    """`serving` ghép `"<category> · $<price>"` — tách lại để hiển thị giá
    nổi bật; nếu không đúng dạng đó thì coi cả chuỗi là danh mục."""
    if not description:
        return "", ""
    category, sep, price = description.rpartition(" · ")
    return (category, price) if sep and price.startswith("$") else (description, "")


def search_products(query: str) -> list[dict]:
    response = requests.get(
        f"{SERVING_BASE_URL}/products/search", params={"q": query, "limit": 12}, timeout=10
    )
    response.raise_for_status()
    return response.json()["items"]


def render_card(
    item: dict, user_id: str, rank: int | None, top_score: float, feature: bool = False
) -> None:
    """`rank=None` là chế độ kết quả tìm kiếm: không số thứ tự, không thanh điểm
    (kết quả sắp theo độ phổ biến, không có điểm model)."""
    category, price = split_description(item.get("description"))
    title = html.escape(item.get("title") or item["product_id"])
    image = (
        f'<img src="{html.escape(item["image_url"], quote=True)}" loading="lazy">'
        if item.get("image_url")
        else '<span style="font-size:2.5rem">🎮</span>'
    )
    share = max(0.0, min(1.0, item["score"] / top_score)) if top_score > 0 else 0.0
    rank_tag = f'<span class="rank">{rank}</span>' if rank is not None else ""
    thumb = f'<div class="thumb">{rank_tag}{image}</div>'
    score_block = (
        f'<div class="bar"><i style="width:{share * 100:.0f}%"></i></div>'
        f'<div class="bar-label">Điểm {item["score"]:.2f}, bằng {share * 100:.0f}% điểm cao nhất</div>'
        if rank is not None and top_score > 0
        else ""
    )
    details = (
        f'<div class="title" title="{title}">{title}</div>'
        f'<div class="cat">{html.escape(category)}</div>'
        f'<div class="price">{html.escape(price)}</div>'
        f"{score_block}"
    )
    with st.container(border=True, key=f"card-{item['product_id']}"):
        if feature:
            image_col, text_col = st.columns([1, 1.3], gap="large")
            with image_col:
                st.markdown(f'<div class="feature">{thumb}</div>', unsafe_allow_html=True)
            with text_col:
                st.markdown(
                    f'<div class="feature">{details}</div>'
                    '<div class="pick-note">'
                    + (
                        "Món hợp nhất với chuỗi hành vi gần đây của user này."
                        if top_score > 0
                        else "Sản phẩm phổ biến nhất hiện tại."
                    )
                    + "</div>",
                    unsafe_allow_html=True,
                )
                clicked = st.button("Đã mua", key=f"buy-{item['product_id']}", use_container_width=True)
        else:
            st.markdown(thumb + details, unsafe_allow_html=True)
            clicked = st.button("Đã mua", key=f"buy-{item['product_id']}", use_container_width=True)
        if clicked:
            send_interact(user_id, item["product_id"])
            st.toast("Đã ghi nhận mua, đang cập nhật gợi ý…", icon="✅")
            st.rerun()


try:
    users = fetch_users()
except requests.RequestException as error:
    st.error(f"Không gọi được serving ({SERVING_BASE_URL}): {error}")
    st.stop()

if not users:
    st.warning("Chưa có user nào trong source-db.")
    st.stop()

AVATAR_COLORS = ("#c96442", "#5f7d5a", "#8a6f9e", "#b8873b", "#4f7a8a", "#a0584f")

# Nhãn dễ nhớ "User N" thay cho user_id thô. `/users` đã sắp theo số tương tác
# (User 1 = nhiều nhất); đóng băng trong session để bấm "Đã mua" (làm đổi số
# tương tác) không làm nhãn nhảy số giữa chừng. User mới được nối tiếp số.
labels: dict[str, str] = st.session_state.setdefault("user_labels", {})
for user in users:
    labels.setdefault(user["user_id"], f"User {len(labels) + 1}")
activity = {u["user_id"]: u["sequence_length"] for u in users}
user_ids = sorted(activity, key=lambda uid: int(labels[uid].split()[1]))


def user_label(uid: str) -> str:
    return labels.get(uid, short_id(uid))

with st.sidebar:
    st.markdown(
        '<div class="brand"><div class="mark">R</div><div>'
        '<div class="name">Recommendation</div><div class="tag">demo gợi ý sản phẩm</div></div></div>'
        '<div class="side-label">Đang xem với tư cách</div>',
        unsafe_allow_html=True,
    )
    profile_slot = st.empty()
    user_id = st.selectbox("Chọn user", user_ids, format_func=user_label, label_visibility="collapsed")
    initials = html.escape(user_label(user_id).split()[-1])
    color = AVATAR_COLORS[sum(map(ord, user_id)) % len(AVATAR_COLORS)]
    profile_slot.markdown(
        f'<div class="profile"><div class="avatar" style="background:{color}">{initials}</div><div>'
        f'<div class="pid">{html.escape(user_label(user_id))}</div>'
        f'<div class="pmeta">{activity.get(user_id, 0)} tương tác</div></div></div>',
        unsafe_allow_html=True,
    )

try:
    homepage = fetch_homepage(user_id)
except requests.RequestException as error:
    st.error(f"Không gọi được serving ({SERVING_BASE_URL}): {error}")
    st.stop()

is_model = homepage["source"] == "model"
with st.sidebar:
    source_note = (
        "AGF-GRU4Rec chấm điểm theo chuỗi hành vi + thuộc tính sản phẩm."
        if is_model
        else "Chưa đủ lịch sử, đang hiện sản phẩm phổ biến."
    )
    st.markdown(
        '<div class="stat"><div class="k">Nguồn gợi ý</div>'
        f'<span class="pill {"model" if is_model else "fallback"}">{html.escape(homepage["source"])}</span>'
        f'<div class="d">{source_note}</div></div>',
        unsafe_allow_html=True,
    )

items = sorted(homepage["items"], key=lambda item: item["score"], reverse=True)
st.markdown(
    f'<div class="masthead"><h1>Bảng xếp hạng gợi ý</h1>'
    f'<div class="who">cho <b>{html.escape(user_label(user_id))}</b>, {len(items)} sản phẩm</div></div>',
    unsafe_allow_html=True,
)

grid_col, history_col = st.columns([3.2, 1], gap="large")

with history_col:
    st.markdown('<div class="panel-title">Đã tương tác</div>', unsafe_allow_html=True)
    history_items = fetch_history(user_id)
    if history_items:
        st.markdown("".join(render_history_row(e) for e in history_items), unsafe_allow_html=True)
    else:
        st.caption("Chưa có lịch sử.")

with grid_col:
    query = st.text_input(
        "Tìm sản phẩm", placeholder="Tìm theo tên hoặc danh mục, ví dụ: zelda, controller", label_visibility="collapsed"
    ).strip()
    if query:
        try:
            found = search_products(query)
        except requests.RequestException as error:
            st.error(f"Không tìm được sản phẩm: {error}")
            found = []
        st.markdown(
            f'<div class="panel-title">{len(found)} kết quả cho “{html.escape(query)}”</div>',
            unsafe_allow_html=True,
        )
        if not found:
            st.caption("Không có sản phẩm khớp. Thử từ khoá ngắn hơn hoặc tên khác.")
        for start in range(0, len(found), GRID_COLUMNS):
            columns = st.columns(GRID_COLUMNS)
            for column, item in zip(columns, found[start : start + GRID_COLUMNS]):
                with column:
                    render_card(item, user_id, None, 0.0)
    elif items:
        top_score = max(item["score"] for item in items)
        render_card(items[0], user_id, 1, top_score, feature=True)
        rest = items[1:]
        for start in range(0, len(rest), GRID_COLUMNS):
            columns = st.columns(GRID_COLUMNS)
            for offset, (column, item) in enumerate(zip(columns, rest[start : start + GRID_COLUMNS])):
                with column:
                    render_card(item, user_id, start + offset + 2, top_score)
