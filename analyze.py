import json, os, time
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError

BASE='https://api.openligadb.de'
TODAY=datetime.now(timezone.utc).astimezone().date().isoformat()
# Only leagues with recognisable, documented OpenLigaDB shortcuts. Coverage varies by season.
TARGETS={'bl1','bl2','bl3','PL','PD','SA','sl1','TSL','asl','Eredivisie','cl','el'}
HEADERS={'User-Agent':'iy05ust-scanner/1.0 (GitHub Actions; public OpenLigaDB API)'}

def get_json(path):
    req=Request(BASE+path,headers=HEADERS)
    with urlopen(req,timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))

def main():
    os.makedirs('data',exist_ok=True)
    leagues=get_json('/getavailableleagues')
    # Determine latest available season for each shortcut, then fetch up to 4 seasons.
    by_shortcut={}
    for l in leagues:
        sc=l.get('leagueShortcut')
        if sc in TARGETS:
            try: season=int(l.get('leagueSeason'))
            except (TypeError,ValueError): continue
            by_shortcut.setdefault(sc,set()).add(season)
    all_matches=[]; errors=[]; fetched=0
    for sc,seasons in sorted(by_shortcut.items()):
        for season in sorted(seasons,reverse=True)[:4]:
            try:
                rows=get_json(f'/getmatchdata/{sc}/{season}')
                if isinstance(rows,list):
                    all_matches.extend(rows); fetched+=1
                time.sleep(1.05)
            except Exception as e:
                errors.append(f'{sc}/{season}: {type(e).__name__}')
    # Determine the machine-readable halftime result type.
    try:
        result_types=get_json('/getresulttypes')
        halftime_ids={x.get('id') for x in result_types if x.get('kind')=='HalfTime'}
    except Exception:
        halftime_ids=set()
    if not halftime_ids:
        errors.append('HalfTime result type could not be identified; no picks generated.')
    def ht_goals(m):
        for r in (m.get('matchResults') or []):
            if r.get('resultTypeID') in halftime_ids:
                a=r.get('pointsTeam1'); b=r.get('pointsTeam2')
                if isinstance(a,(int,float)) and isinstance(b,(int,float)): return int(a)+int(b)
        return None
    # Historical sample for each team, sorted newest first; only finished games with HT score.
    team_games={}
    for m in all_matches:
        if not m.get('matchIsFinished'): continue
        g=ht_goals(m)
        if g is None: continue
        dt=m.get('matchDateTimeUTC') or m.get('matchDateTime') or ''
        for key in ('team1','team2'):
            team=(m.get(key) or {}).get('teamName')
            if team: team_games.setdefault(team,[]).append((dt,g))
    for t in team_games: team_games[t].sort(key=lambda x:x[0],reverse=True)
    fixtures=[]
    seen=set()
    for m in all_matches:
        dt=m.get('matchDateTimeUTC') or m.get('matchDateTime') or ''
        if not dt or dt[:10]!=TODAY or m.get('matchIsFinished'): continue
        mid=m.get('matchID')
        if mid in seen: continue
        seen.add(mid)
        h=(m.get('team1') or {}).get('teamName'); a=(m.get('team2') or {}).get('teamName')
        if not h or not a: continue
        hs=team_games.get(h,[])[:30]; as_=team_games.get(a,[])[:30]
        if len(hs)<30 or len(as_)<30: continue
        hr=sum(1 for _,g in hs if g>=1)/30*100
        ar=sum(1 for _,g in as_ if g>=1)/30*100
        # Simple transparent historical-frequency blend, not a calibrated probability.
        score=round((hr+ar)/2,1)
        fixtures.append({'id':mid,'date':dt,'league':m.get('leagueName'),'home':h,'away':a,'home_rate':round(hr,1),'away_rate':round(ar,1),'historical_rate':score,'sample_each':30,'odds':None,'odds_status':'OpenLigaDB oran sağlamıyor'})
    fixtures.sort(key=lambda x:(-x['historical_rate'],x['date']))
    picks=[x for x in fixtures if x['historical_rate']>=85][:10]
    output={'updated_at':datetime.now(timezone.utc).isoformat(),'date':TODAY,'source':'OpenLigaDB','fixtures_scanned':len(seen),'history_matches_loaded':len(all_matches),'league_seasons_fetched':fetched,'halftime_result_type_found':bool(halftime_ids),'odds_available':False,'note':'historical_rate is the average of each team’s last 30 match first-half goal frequencies; it is not a calibrated future probability. Odds are unavailable and the 1.30 odds filter cannot be verified.','picks':picks,'errors':errors}
    with open('data/latest.json','w',encoding='utf-8') as f: json.dump(output,f,ensure_ascii=False,indent=2)
    print(f"Date: {TODAY}")
    print(f"League seasons fetched: {fetched}")
    print(f"Matches loaded: {len(all_matches)}")
    print(f"Today's fixtures: {len(seen)}")
    print(f"Selected matches: {len(picks)}")
    print('Odds: unavailable from OpenLigaDB; minimum 1.30 cannot be checked.')
    if errors: print('Warnings:', '; '.join(errors[:8]))

if __name__=='__main__': main()
