"""Render public GitHub activity as a self-contained SVG. Uses only stdlib."""
import datetime as dt
import html
import json
import os
from pathlib import Path
import urllib.request
from collections import Counter

USER = os.environ.get('PROFILE_USER', 'raihanadepurnomo')
TOKEN = os.environ['GITHUB_TOKEN']

def request(path, payload=None):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request('https://api.github.com/' + path, data=data,
        headers={'Authorization': 'Bearer ' + TOKEN, 'User-Agent': 'nahiar-profile',
                 'Accept': 'application/vnd.github+json'})
    with urllib.request.urlopen(req, timeout=45) as response:
        return json.load(response)

query = '''query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount weekday}}}}}}'''
response = request('graphql', {'query': query, 'variables': {'login': USER}})
if response.get('errors'):
    raise RuntimeError('GitHub contribution query failed')
calendar = response['data']['user']['contributionsCollection']['contributionCalendar']
repos = []
page = 1
while True:
    batch = request(f'users/{USER}/repos?per_page=100&type=owner&page={page}')
    repos.extend(batch)
    if len(batch) < 100:
        break
    page += 1
owned = [r for r in repos if not r['fork']]
languages = Counter(r['language'] for r in owned if r['language'])
days = [d for w in calendar['weeks'] for d in w['contributionDays']]
longest = run = 0
for day in days:
    run = run + 1 if day['contributionCount'] else 0
    longest = max(longest, run)
svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="530" viewBox="0 0 1000 530" role="img" aria-labelledby="title desc">',
       '<title id="title">Raihan’s GitHub activity</title>',
       '<desc id="desc">Public repository totals, contribution activity over the last year, and primary languages of original public repositories.</desc>',
       '<style>text{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Arial,sans-serif}.label{fill:#b4b8c8;font-size:12px;letter-spacing:1px}.value{fill:#f9f7f2;font-size:38px;font-weight:600}</style>',
       '<rect width="1000" height="530" rx="20" fill="#070910"/>']
def text(x, y, content, attrs=''):
    svg.append(f'<text x="{x}" y="{y}" {attrs}>{html.escape(str(content))}</text>')

text(36, 38, 'ACTIVITY / THE WORK BEHIND THE WORK', 'class="label"')
metrics = [(calendar['totalContributions'], 'CONTRIBUTIONS · LAST YEAR'),
           (len(repos), 'PUBLIC REPOSITORIES'),
           (sum(r['stargazers_count'] for r in owned), 'STARS · ORIGINAL REPOS'),
           (f'{longest} days', 'LONGEST STREAK · LAST YEAR')]
for i, (value, label) in enumerate(metrics):
    x = 36 + i * 236
    svg.append(f'<rect x="{x}" y="62" width="220" height="105" rx="10" fill="#121622" stroke="#232736"/>')
    text(x + 16, 111, f'{value:,}' if isinstance(value, int) else value, 'class="value"')
    text(x + 16, 145, label, 'fill="#b4b8c8" font-size="10"')
text(36, 205, 'A YEAR IN SMALL STEPS', 'class="label"')
colors = ['#171d2c', '#354560', '#627da5', '#95afd8', '#c1d3ff']
maximum = max(d['contributionCount'] for d in days) or 1
step = min(17, 922 / len(calendar['weeks']))
for wi, week in enumerate(calendar['weeks']):
    for day in week['contributionDays']:
        n = day['contributionCount']
        level = 0 if not n else min(4, 1 + int(n / maximum * 3))
        x, y = 36 + wi * step, 223 + day['weekday'] * 16
        svg.append(f'<rect x="{x:.1f}" y="{y}" width="12" height="12" rx="3" fill="{colors[level]}"><title>{day["date"]}: {n} contributions</title></rect>')
text(36, 372, 'PRIMARY LANGUAGES', 'class="label"')
text(36, 393, 'Original public repositories · counted by primary language', 'fill="#b4b8c8" font-size="11"')
total = sum(languages.values()) or 1
x = 36
palette = ['#c1d3ff', '#ffcf97', '#9c91d8', '#7bb3b2', '#7186ab', '#b4b8c8']
top = languages.most_common(5)
if len(languages) > 5:
    top.append(('Other', sum(v for _, v in languages.most_common()[5:])))
for i, (language, count) in enumerate(top):
    width = 928 * count / total
    svg.append(f'<rect x="{x:.2f}" y="411" width="{width:.2f}" height="9" fill="{palette[i]}"/>')
    lx = 36 + i * 154
    svg.append(f'<circle cx="{lx + 4}" cy="448" r="4" fill="{palette[i]}"/>')
    text(lx + 15, 452, f'{language} {count / total:.0%}', 'fill="#f9f7f2" font-size="12"')
    x += width
stamp = dt.datetime.now(dt.timezone.utc).strftime('%d %b %Y · %H:%M UTC')
text(36, 501, f'PUBLIC GITHUB DATA · UPDATED {stamp}', 'fill="#b4b8c8" font-size="10" letter-spacing="1"')
svg.append('</svg>')
out = Path(os.environ.get('STATS_OUTPUT', 'dist/github-stats.svg'))
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text('\n'.join(svg), encoding='utf-8')
print(f'Generated {out}: {len(repos)} repositories, {calendar["totalContributions"]} contributions')
