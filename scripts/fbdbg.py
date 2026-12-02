import os,requests,json
t=os.environ["FB_PAGE_TOKEN"]; G="https://graph.facebook.com/v21.0"; v="1830701871544242"
for path,params in [(f"{v}/video_insights",{}),(f"{v}/video_insights",{"metric":"fb_reels_total_plays,post_impressions_unique"}),("me/insights",{"metric":"page_impressions_unique","period":"day"})]:
    r=requests.get(f"{G}/{path}",params={**params,"access_token":t},timeout=30)
    print(path,params,r.status_code,r.text[:400])
