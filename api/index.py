from flask import Flask, request, jsonify
import requests
import statistics
from datetime import datetime, timedelta

app = Flask(__name__)

THINGSPEAK_CHANNEL_ID = "3604491"
THINGSPEAK_READ_API_KEY = "34RLAAJYVBIU6OZ8"

@app.route('/', methods=['GET', 'POST'])
def query_thingspeak():
    # 1. 解析参数
    if request.method == 'POST' and request.is_json:
        params = request.json
    else:
        params = request.args

    days = int(params.get('days', 1))
    minutes = int(params.get('minutes', 0))
    average = int(params.get('average', 30))
    results = int(params.get('results', 50))

    # 2. 构建 ThingSpeak URL
    url = f"http://api.thingspeak.com/channels/{THINGSPEAK_CHANNEL_ID}/feeds.json?api_key={THINGSPEAK_READ_API_KEY}"
    if minutes > 0:
        url += f"&minutes={minutes}"
    elif days > 0:
        url += f"&days={days}"
    if average > 0:
        url += f"&average={average}"
    if results > 0:
        url += f"&results={results}"

    # 3. 请求数据
    try:
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        feeds = resp.json().get("feeds", [])
    except Exception as e:
        return jsonify({"text": f"云端查询失败: {str(e)}"})

    if not feeds:
        return jsonify({"text": "云端没有查询到记录。"})

    # 4. 提取并计算
    temps = [float(f['field1']) for f in feeds if f.get('field1')]
    humis = [float(f['field2']) for f in feeds if f.get('field2')]
    
    if not temps:
        return jsonify({"text": "没有有效的温度数据。"})

    max_temp, min_temp = max(temps), min(temps)
    avg_temp = sum(temps) / len(temps)
    avg_humi = sum(humis) / len(humis) if humis else 0
    
    # 波动与舒适度
    temp_std = statistics.stdev(temps) if len(temps) > 1 else 0.0
    trend_str = "温度非常平稳" if temp_std < 1.0 else ("温度有些许波动" if temp_std < 3.0 else "温度忽冷忽热")
    
    if avg_temp < 18: comfort_str = "偏冷"
    elif avg_temp > 28: comfort_str = "偏热"
    else:
        comfort_str = "空气干燥" if avg_humi < 30 else ("感觉潮湿" if avg_humi > 70 else "非常舒适宜人")

    # 时间转换
    latest_time_utc = feeds[-1]['created_at']
    dt = datetime.strptime(latest_time_utc, "%Y-%m-%dT%H:%M:%SZ")
    time_str = (dt + timedelta(hours=8)).strftime("%m月%d日 %H点%M分")

    summary = f"共{len(feeds)}条记录（最新于{time_str}）。温度{min_temp:.1f}到{max_temp:.1f}度，平均{avg_temp:.1f}度。环境评估：{trend_str}，整体{comfort_str}。"
    
    return jsonify({"text": summary})
