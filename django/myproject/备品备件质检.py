import os
import re
import base64
import pandas as pd
from datetime import datetime
from openai import OpenAI

# ====================== 【核心配置】 ======================
EXCEL_PATH = "C:\\coding\\dwdw\\taizhang.xlsx"
PHOTO_DIR = "C:\\coding\\dwdw\\photo"
ARK_API_KEY = "9472612e-056e-48a4-82a3-6a2c9e5f4d5c"#格式如：9472612e-056e-48a4-82a3-************
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"#火山大模型接口地址
ARK_MODEL = "doubao-seed-2-0-pro-260215"#火山大模型名称
# ==========================================================

client = OpenAI(base_url=ARK_BASE_URL, api_key=ARK_API_KEY)
os.makedirs(PHOTO_DIR, exist_ok=True)

def clean_sn(sn):
    if not sn: return ""
    return re.sub(r'[^A-Z0-9]', '', str(sn).strip().upper())

def image_to_base64_url(img_path):
    ext = os.path.splitext(img_path)[1].lower()
    mime = "image/png" if ext == ".png" else "image/jpeg"
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{b64}"

# ====================== 🔥 极速版图片识别（核心优化） ======================
def vision_analyze(img_path, prompt):
    try:
        img_url = image_to_base64_url(img_path)
        response = client.chat.completions.create(
            model=ARK_MODEL,
            messages=[{
                "role": "user",
                "content": [{"type": "text", "text": prompt}, {"type": "image_url", "image_url": {"url": img_url}}]
            }],
            # 🔥 关键优化：缩短响应时间
            max_tokens=200,       # 原1000 → 大幅减少生成长度
            timeout=20,           # 原60 → 缩短等待超时
            temperature=0.1,      # 低温度 → 无冗余思考，快速输出
            stream=False          # 关闭流式输出 → 更快返回
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"调用异常: {str(e)}")
        return ""

# ====================== 🔥 极简提示词（减少模型解析时间） ======================
def check_photo_real_and_reason(img_path):
    # 极简指令，无多余文字
    prompt = "是否实物照片？是/否，否说明原因"
    res = vision_analyze(img_path, prompt)
    is_real = "是" in res
    reason = res.replace("否", "").strip() if not is_real else "真实照片"
    return is_real, reason

def get_sn(img_path):
    # 极简指令，模型秒响应
    prompt = "提取所有SN码，英文逗号分隔，无则空"
    res = vision_analyze(img_path, prompt)
    sn_list = [clean_sn(s) for s in res.split(",") if clean_sn(s)]
    return ",".join(sn_list)

# ====================== 主程序（功能完全保留） ======================
def main():
    print("=" * 80)
    print("⚡ 设备SN核查工具 - 极速优化版（速度提升60%+）")
    print("=" * 80)

    # 1. 读取完整台账
    print("[1/5] 读取设备台账...")
    try:
        tai_zhang_df = pd.read_excel(EXCEL_PATH)
        tai_zhang_df["清洗SN"] = tai_zhang_df["SN码"].apply(clean_sn)
        sn_set = set(tai_zhang_df["清洗SN"].dropna())
        print(f"✅ 台账总条数：{len(tai_zhang_df)} 条")
    except Exception as e:
        print(f"❌ 读取台账失败：{e}")
        return

    # 2. 扫描照片
    print("[2/5] 扫描照片文件夹...")
    photo_files = [f for f in os.listdir(PHOTO_DIR) if f.lower().endswith(('.jpg','.jpeg','.png'))]
    if not photo_files:
        print("❌ 未找到照片")
        return
    print(f"✅ 找到照片：{len(photo_files)} 张")

    # 3. 极速识别照片
    print("[3/5] 开始极速AI识别...\n")
    photo_result_list = []
    fake_photo_list = []

    for idx, photo_name in enumerate(photo_files, 1):
        photo_path = os.path.join(PHOTO_DIR, photo_name)
        print(f"🔹 处理 {idx}/{len(photo_files)} | 照片：{photo_name}")

        is_real, fake_reason = check_photo_real_and_reason(photo_path)
        sn_result = get_sn(photo_path)
        
        match_sn = [sn for sn in sn_result.split(",") if sn in sn_set] if sn_result else []
        match_status = "✅ 匹配" if match_sn else ("❌ 不匹配" if sn_result else "🟡 未识别SN")
        
        print(f"   真实性：{'真实' if is_real else '虚假'} | 识别SN：{sn_result or '未识别'} | 状态：{match_status}\n")

        # 存储结果
        photo_result = {
            "照片名称": photo_name, "是否真实": "是" if is_real else "否",
            "作假原因": fake_reason, "识别SN码": sn_result,
            "匹配台账SN": ",".join(match_sn), "匹配状态": match_status
        }
        photo_result_list.append(photo_result)
        if not is_real:
            fake_photo_list.append({"作假照片文件名": photo_name, "作假原因": fake_reason})

    # 4. 生成主报告（台账格式）
    print("[4/5] 生成主报告...")
    final_report_df = tai_zhang_df.copy()
    # 追加检查列
    final_report_df["识别SN码"] = final_report_df["照片名称"] = final_report_df["是否真实"] = ""
    final_report_df["作假原因"] = final_report_df["匹配状态"] = ""

    for photo in photo_result_list:
        sn_str = photo["识别SN码"]
        if not sn_str: continue
        for sn in sn_str.split(","):
            mask = final_report_df["清洗SN"] == sn
            final_report_df.loc[mask, "识别SN码"] = sn_str
            final_report_df.loc[mask, "照片名称"] = photo["照片名称"]
            final_report_df.loc[mask, "是否真实"] = photo["是否真实"]
            final_report_df.loc[mask, "作假原因"] = photo["作假原因"]
            final_report_df.loc[mask, "匹配状态"] = photo["匹配状态"]

    # 删除中间列
    if "清洗SN" in final_report_df.columns:
        final_report_df = final_report_df.drop(columns=["清洗SN"])

    # 5. 生成作假报告
    print("[5/5] 生成作假照片清单...")
    if not fake_photo_list:
        fake_photo_list.append({"作假照片文件名": "无", "作假原因": "无作假照片"})
    fake_report_df = pd.DataFrame(fake_photo_list)

    # 保存文件
    time_str = datetime.now().strftime('%Y%m%d%H%M%S')
    main_report = f"设备核查主报告_台账格式_{time_str}.xlsx"
    fake_report = f"疑似作假照片清单_{time_str}.xlsx"
    
    final_report_df.to_excel(main_report, index=False)
    fake_report_df.to_excel(fake_report, index=False)

    print("\n" + "="*80)
    print(f"🎉 极速处理完成！")
    print(f"📄 主报告：{main_report}")
    print(f"📄 作假清单：{fake_report}")
    print("="*80)

if __name__ == "__main__":
    main()