from html import escape


def html_report(rows):
    columns = ('build','map','creature','sessions','wins','losses','abandoned','win_rate','weighted_dps','deaths')
    def text(value):
        return escape('n/a' if value is None else str(value))
    header = ''.join(f'<th>{text(column.replace("_"," "))}</th>' for column in columns)
    body = ''.join('<tr>'+''.join(f'<td>{text(row[column])}</td>' for column in columns)+'</tr>' for row in rows)
    maximum = max((row['weighted_dps'] for row in rows), default=1) or 1
    chart = []
    for row in rows:
        label = text(f"{row['build']} / {row['map']} / {row['creature']}")
        width = row['weighted_dps'] / maximum * 100
        chart.append(f'<div class="cohort">{label}<div class="track"><div class="bar" style="width:{width:.3f}%"></div></div><strong>{row["weighted_dps"]:.3f} damage/s · n={row["sessions"]}</strong></div>')
    return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Playtest Ledger report</title><style>body{font:16px system-ui;margin:32px auto;padding:0 20px;max-width:1100px;background:#101923;color:#dce8f1}h1{color:#e8c787}table{border-collapse:collapse;width:100%;font-size:14px}th,td{padding:10px;text-align:left;border-bottom:1px solid #344353}.table{overflow:auto}.track{background:#243645;height:12px;margin:8px 0}.bar{background:#82c5c0;height:100%}.cohort{margin:22px 0}p{line-height:1.6;color:#b5c9d6}</style><h1>Playtest Ledger</h1><p>Local encounter summary. Win rate excludes abandoned sessions; weighted DPS is total damage divided by total session time. Sample sizes are shown. Small or unbalanced cohorts are not evidence of a causal balance change.</p>'+''.join(chart)+'<div class="table"><table><thead><tr>'+header+'</tr></thead><tbody>'+body+'</tbody></table></div></html>'
