#!/usr/bin/env python3
"""Pull EIA weekly residential heating oil and propane prices (dollars per gallon, excluding taxes)
by state from the Heating Oil and Propane Update page -> data/hp-vs-gas/eia-oil-propane.json.
Heat contents come from EIA's Btu page. States EIA does not report are left out (never filled)."""
import re, json, html, subprocess, datetime, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = "Mozilla/5.0"
URL = "https://www.eia.gov/petroleum/heatingoilpropane/"
BTU = "https://www.eia.gov/energyexplained/units-and-calculators/british-thermal-units.php"
def get(u):
    return subprocess.run(["curl","-sL","-m","60","-A",UA,u],capture_output=True,text=True).stdout
def rows(seg):
    out=[]
    for r in re.findall(r'<tr[^>]*>(.*?)</tr>',seg,re.S):
        c=[html.unescape(re.sub(r'<[^>]+>','',x)).strip() for x in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>',r,re.S)]
        out.append(c)
    return out
def table(s,title):
    i=s.find(title); assert i>=0,title
    j=s.find('</table>',i)
    rs=rows(s[i:j]); date=None; d={}
    for c in rs:
        if len(c)>=2 and re.match(r'\d+/\d+/\d+',c[1]): date=c[1]
        elif len(c)>=2 and re.match(r'^-?\d+\.\d+$',c[1]): d[c[0]]=float(c[1])
    return date,d
s=get(URL)
od,oil=table(s,'Residential Heating Oil <em>')
pd,prop=table(s,'Residential Propane <em>')
b=re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',html.unescape(get(BTU))))
oilbtu=int(re.search(r'Heating oil\s*1 gallon=([\d,]+) Btu',b).group(1).replace(',',''))
propbtu=int(re.search(r'Propane\s*1 gallon=([\d,]+) Btu',b).group(1).replace(',',''))
def mdy(x):
    m,d_,y=x.split('/');return f"20{y}-{int(m):02d}-{int(d_):02d}" if len(y)==2 else f"{y}-{int(m):02d}-{int(d_):02d}"
res={"source":URL,"btu_source":BTU,"unit":"dollars per gallon, residential, excluding taxes",
 "week_of":{"heating_oil":mdy(od),"propane":mdy(pd)},"read_on":datetime.date.today().isoformat(),
 "btu_per_gallon":{"heating_oil":oilbtu,"propane":propbtu},"heating_oil":oil,"propane":prop}
json.dump(res,open(os.path.join(ROOT,'data/hp-vs-gas/eia-oil-propane.json'),'w'),indent=1)
print(res["week_of"],oilbtu,propbtu,len(oil),len(prop)); print({k:oil[k] for k in list(oil)[:6]})
