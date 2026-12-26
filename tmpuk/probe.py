import csv,io,json,os,re,sys,urllib.parse,urllib.request
sys.path.insert(0,'scripts')
import awin_feeds as A, ebay_enrich as E
from make_amazon_links import US_ONLY
from concurrent.futures import ThreadPoolExecutor
lim={'skin':152,'makeup':150,'hair':90,'frag':80,'body':60,'acc':20}
rows=[r for r in csv.DictReader(open('data/top-us-products.csv')) if r['rank'].isdigit() and int(r['rank'])<=lim.get(r['cat'],0)]
seen=set();top=[]
for r in rows:
    k=(r['cat'],r['rank'])
    if k in seen or r['brand']=='Celixi': continue
    seen.add(k);top.append(r)
br={A.norm(r['brand']) for r in top}
feeds=None
for lu in (f"https://ui.awin.com/productdata-darwin-download/publisher/{A.PUB}/{A.KEY}/1/feedList",f"https://productdata.awin.com/datafeed/list/apikey/{A.KEY}"):
    try: feeds=list(csv.DictReader(io.StringIO(A.get(lu).decode('utf-8-sig','replace')))); break
    except Exception: print('feedlist failed')
def clean(s): return s.replace(A.KEY,'KEY')
for f in feeds or []:
    st=(f.get('Membership Status') or '').lower()
    if A.REGION.get((f.get('Primary Region') or '').upper())!='UK' or st not in('active','joined'): continue
    if re.search('simbye|skinchem|avant',f['Advertiser Name'],re.I): continue
    url=(f.get('URL') or '').strip()
    if '/columns/' in url: url=re.sub(r'/columns/[^/]*/',f'/columns/{A.COLS}/',url)
    if not url.startswith('http'): url=f"https://productdata.awin.com/datafeed/download/apikey/{A.KEY}/fid/{f['Feed ID']}/format/csv/delimiter/%2C/compression/gzip/columns/{A.COLS}/"
    try: t=A.get(url).decode('utf-8-sig','replace')
    except Exception as x: print('feed failed',f['Advertiser Name']); continue
    first=t.split('\n',1)[0]
    n=0
    for r in map(A.google_to_awin,csv.DictReader(io.StringIO(t),delimiter='\t' if first.count('\t')>first.count(',') else ',')):
        b=A.norm(r.get('brand_name'))
        if b in br or any(b.startswith(x+' ') or x.startswith(b+' ') for x in br if b):
            n+=1;print('AWROW',json.dumps([f['Advertiser Name'],r.get('brand_name'),r.get('product_name'),r.get('search_price'),r.get('currency'),r.get('in_stock'),r.get('ean')]))
    print('AWFEED',f['Advertiser Name'],n)
tok=E.token(os.environ['EBAY_CLIENT_ID'],os.environ['EBAY_CLIENT_SECRET'])
def one(r):
    if r['brand'] in US_ONLY: return None
    q=re.sub(r'\b\d+(\.\d+)?\s*(fl\.? )?oz\b','',r['brand']+' '+r['name']).strip()
    p=urllib.parse.urlencode({'limit':'20','q':q,'filter':'buyingOptions:{FIXED_PRICE},conditions:{NEW},itemLocationCountry:GB,deliveryCountry:GB'})
    rq=urllib.request.Request(f"{E.API}/buy/browse/v1/item_summary/search?{p}",headers={'Authorization':f'Bearer {tok}','X-EBAY-C-MARKETPLACE-ID':'EBAY_GB','X-EBAY-C-ENDUSERCTX':'affiliateCampaignId=5339273047'})
    try: it=json.load(urllib.request.urlopen(rq,timeout=30)).get('itemSummaries',[])
    except Exception as x: return [r['id'],str(x)]
    return [r['id'],[[i.get('title'),i['price']['value'],i['price']['currency'],i.get('condition'),(i.get('seller') or {}).get('feedbackPercentage'),(i.get('seller') or {}).get('feedbackScore'),((i.get('shippingOptions') or [{}])[0].get('shippingCost') or {}).get('value')] for i in it if i.get('price')],(it[0].get('itemAffiliateWebUrl') if it else None)]
with ThreadPoolExecutor(6) as ex:
    for o in ex.map(one,top):
        if o: print('EBROW',json.dumps(o))
