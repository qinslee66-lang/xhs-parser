from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import requests
from bs4 import BeautifulSoup
import re
import json

app = FastAPI()

# 允许跨域请求（让 AI Studio 能调用它）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 模拟浏览器头，防止被小红书直接拦截
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
    "Accept-Language": "zh-CN,zh;q=0.9",
}

@app.get("/parse")
async def parse_xhs_note(url: str):
    try:
        # 1. 发送请求获取网页内容
        # 注意：小红书有反爬机制，这里使用基础请求。如果失效，可能需要更高级的代理或 Selenium
        response = requests.get(url, headers=HEADERS, timeout=10)
        
        if response.status_code != 200:
            raise HTTPException(status_code=400, detail="无法访问该链接，可能是链接错误或网络问题")

        html = response.text
        soup = BeautifulSoup(html, 'html.parser')

        # 2. 尝试提取关键信息 (基于小红书网页版常见结构)
        # 注意：小红书网页结构经常变动，这里是通用提取逻辑
        
        title = ""
        content = ""
        tags = []

        # 提取标题 (通常在 h1 标签或特定 class 中)
        title_tag = soup.find('h1', class_=re.compile(r'title'))
        if title_tag:
            title = title_tag.get_text(strip=True)
        else:
            # 备用方案：查找 meta 标签
            meta_title = soup.find('meta', property='og:title')
            if meta_title and meta_title.get('content'):
                title = meta_title['content']

        # 提取正文 (通常在 section 或 div 中)
        # 小红书正文往往在 script 标签的 JSON 数据里，或者特定的 div
        content_div = soup.find('div', class_=re.compile(r'desc|content'))
        if content_div:
            content = content_div.get_text(strip=True)
        else:
            # 尝试从 script 标签中提取 JSON 数据 (更准确)
            scripts = soup.find_all('script')
            for script in scripts:
                if script.string and 'noteData' in script.string:
                    # 简单的正则提取 JSON 部分 (简化版)
                    match = re.search(r'window\.__INITIAL_STATE__\s*=\s*(.*?);', script.string, re.DOTALL)
                    if match:
                        try:
                            data = json.loads(match.group(1))
                            note_info = data.get('note', {}).get('noteDetailMap', {})
                            if note_info:
                                key = list(note_info.keys())[0]
                                note_data = note_info[key].get('note', {})
                                title = note_data.get('title', title)
                                content = note_data.get('desc', content)
                                # 提取标签
                                tag_list = note_data.get('tagList', [])
                                tags = [t.get('name', '') for t in tag_list if t.get('name')]
                        except:
                            pass

        # 如果没有提取到内容，返回提示
        if not title and not content:
            return {
                "success": False,
                "message": "未能自动解析出内容。可能因为小红书更新了反爬策略，或者该笔记需要登录才能查看。建议用户直接提供截图。",
                "raw_title": title,
                "raw_content": content[:200] + "..." if content else ""
            }

        return {
            "success": True,
            "url": url,
            "title": title,
            "content": content,
            "tags": tags,
            "type": "video" if "video" in html.lower() else "image" # 简单判断
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"解析出错：{str(e)}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
