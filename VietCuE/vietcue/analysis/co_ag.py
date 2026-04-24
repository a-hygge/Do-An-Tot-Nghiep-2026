"""§7.1 observational cue split (CAMeL-style): Contextualised (Co) items carry
an explicit Vietnamese marker, Agnostic (Ag) items carry none.

    python -m vietcue.analysis.co_ag

Delta_Co-Ag is pooled over all 19 models x 247 items. Two two-sided
Mann-Whitney U tests are reported: on the pooled 4,693 scores (as in the
earlier drafts; the 19 scores of one question are not independent, so this p
is optimistic) and on the 247 per-question means over the 19 models (106 Co
vs 141 Ag), which treats the question as the unit. Tags come from the regex markers
below (automatic tagging; no manual override was applied).
"""
import re

import pandas as pd
from scipy.stats import mannwhitneyu

from vietcue import data, paths
from vietcue.utils import write_table

VN_MARKERS = {
    'geo': [r'\bở việt nam\b', r'\btại việt nam\b', r'\bcủa việt nam\b', r'\bnước ta\b', r'\bviệt nam\b'],
    'people': [r'\bngười việt\b', r'\bdân tộc việt\b', r'\bngười việt nam\b', r'\bdân tộc kinh\b', r'\b54 dân tộc\b'],
    'dynasty': [r'\btriều (lý|trần|lê|nguyễn|đinh|ngô|hồ|mạc|tây sơn)\b', r'\bnhà (lý|trần|lê|nguyễn|hồ|mạc)\b',
                r'\bvăn lang\b', r'\bâu lạc\b'],
    'place': [r'\b(hà nội|huế|sài gòn|tp\.? ?hcm|đà nẵng|thăng long|'
              r'hải phòng|cần thơ|nha trang|hội an|đà lạt)\b',
              r'\b(sông hồng|sông cửu long|sông mã|sông đà)\b'],
    'law_vn': [r'\bhiến pháp (19|20)\d{2}\b', r'\bbộ luật (dân sự|hình sự|lao động|hồng đức|tố tụng)\b',
               r'\bluật (hôn nhân|đất đai|lao động|doanh nghiệp|giáo dục|bảo hiểm)\b',
               r'\bquốc hội\b', r'\btòa án nhân dân\b'],
    'culture': [r'\b(áo dài|áo bà ba|nón lá|khăn đóng)\b',
                r'\b(phở|bánh chưng|bánh tét|bún chả|chả cá|nem rán|bún bò huế|cao lầu)\b',
                r'\b(ca trù|quan họ|chèo|tuồng|cải lương|nhã nhạc|chầu văn|'
                r'hát xoan|đờn ca tài tử|ví giặm|bài chòi)\b',
                r'\b(đàn bầu|đàn tranh|đàn tỳ bà|đàn nhị|đàn nguyệt)\b',
                r'\b(văn miếu|quốc tử giám|hoàng thành|chùa một cột|lăng bác)\b',
                r'\b(tết nguyên đán|tết trung thu|lễ hội gióng|giỗ tổ hùng vương|đền hùng)\b'],
    'person': [r'\b(hồ chí minh|võ nguyên giáp)\b',
               r'\b(lý thái tổ|lý công uẩn|lý thường kiệt|trần hưng đạo|trần quốc tuấn)\b',
               r'\b(lê lợi|nguyễn huệ|quang trung|hai bà trưng|bà triệu|ngô quyền)\b',
               r'\b(an dương vương|hùng vương|đinh tiên hoàng)\b', r'\b(trần ngọc thêm|phan ngọc)\b'],
}
PATTERNS = [(cat, p) for cat, ps in VN_MARKERS.items() for p in ps]


def tag(question: str) -> tuple[str, list[str]]:
    """'Co' if any marker matches the lower-cased question, else 'Ag'."""
    q = question.lower()
    hits = [f'{cat}:{m.group(0)}' for cat, p in PATTERNS if (m := re.search(p, q))]
    return ('Co' if hits else 'Ag'), hits


def main():
    items = data.test_items()
    tags = pd.DataFrame([{'qid': q, 'tag': tag(it['question'])[0], 'markers': ';'.join(tag(it['question'])[1])}
                         for q, it in items.items()])
    paths.TABLES.mkdir(parents=True, exist_ok=True)
    tags.to_csv(paths.TABLES / 'co_ag_tags.csv', index=False, encoding='utf-8-sig')
    print(tags.tag.value_counts().to_string())

    df = data.leaderboard_frame().merge(tags[['qid', 'tag']], on='qid')
    co, ag = df[df.tag == 'Co'].score, df[df.tag == 'Ag'].score
    u, p = mannwhitneyu(co, ag, alternative='two-sided')
    print(f'\nPooled over {df.model.nunique()} models: mean Co {co.mean():.3f}, Ag {ag.mean():.3f}, '
          f'Delta_Co-Ag = {co.mean() - ag.mean():+.3f} (Mann-Whitney p = {p:.2g})')

    qmean = df.groupby(['qid', 'tag']).score.mean().reset_index()
    qco, qag = qmean[qmean.tag == 'Co'].score, qmean[qmean.tag == 'Ag'].score
    _, pq = mannwhitneyu(qco, qag, alternative='two-sided')
    print(f'Question level ({len(qco)} Co vs {len(qag)} Ag means): '
          f'Delta = {qco.mean() - qag.mean():+.3f} (Mann-Whitney p = {pq:.3f})')

    per_model = (df[df.tag == 'Co'].groupby('model').score.mean()
                 - df[df.tag == 'Ag'].groupby('model').score.mean()).sort_values()
    write_table(per_model.to_frame('delta_co_minus_ag'), 'co_ag_per_model',
                '§7.1 per-model Delta Co-Ag (mean CSAT)', '%.3f')


if __name__ == '__main__':
    main()
