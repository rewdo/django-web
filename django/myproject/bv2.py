import os
import re
import base64
import pandas as pd
from datetime import datetime
from openai import OpenAI

# ====================== 【核心配置 - 无修改】 ======================
EXCEL_PATH = "C:\\coding\\dwdw\\taizhang.xlsx"       # 台账路径
PHOTO_DIR = "C:\\coding\\dwdw\\photo"          # 照片文件夹
ARK_API_KEY = "9472612e-056e-48a4-82a3-6a2c9e5f4d5c"
ARK_BASE_URL = "https://ark.cn-beijing.volces.com/api/v3"
ARK_MODEL = "doubao-seed-2-0-pro-260215"
# ==========================================================

client = OpenAI(base_url=ARK_BASE_URL, api_key=ARK_API_KEY)
os.makedirs(PHOTO_DIR, exist_ok=True)

def clean_sn(sn):
    """清洗单个SN码，仅保留字母数字"""
    if not sn:
        return ""
    return re.sub(r'[^A-Z0-9]', '', str(sn).strip().upper())

def image_to_base64_url(img_path):
    ext = os.path.splitext(img_path)[1].lower()
    mime = "image/png" if ext == ".png" else "image/jpeg"
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime};base64,{b64}"

# ====================== 图片识别调用 ======================
def vision_analyze(img_path, prompt):
    try:
        img_url = image_to_base64_url(img_path)
        response = client.chat.completions.create(
            model=ARK_MODEL,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": img_url}}
                    ]
                }
            ],
            max_tokens=1000,
            timeout=60
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        print(f"调用异常: {str(e)}")
        return ""

# ====================== 真实性判断 + 作假原因 ======================
def check_photo_real_and_reason(img_path):
    # 同时返回是否真实 + 作假原因
    prompt = "这张图片是真实的实物设备标签照片吗？只回答：是 或 否，虚假请说明原因"
    res = vision_analyze(img_path, prompt)
    is_real = "是" in res
    reason = res.replace("否", "").strip() if not is_real else "真实照片"
    return is_real, reason

# ====================== 多SN码识别（逗号分隔） ======================
def get_sn(img_path):
    prompt = """
    图片里有设备标签，找到所有 SN: 后面的编码
    规则：
    1. 只返回SN码，不要任何其他文字
    2. 多个SN码用【英文逗号】分隔，例如：STAR1623E4E1,STAR15170F31
    3. 没有则返回空
    """
    res = vision_analyze(img_path, prompt)
    sn_list = [clean_sn(s) for s in res.split(",") if clean_sn(s)]
    return ",".join(sn_list)

# ====================== 主程序（新增双报告功能） ======================
def main():
    print("=" * 80)
    print("✅ 设备SN核查工具 - 台账格式输出+作假照片独立报告版")
    print("=" * 80)

    # 1. 读取【完整台账数据】（保留原始格式）
    print("[1/5] 读取完整设备台账...")
    try:
        tai_zhang_df = pd.read_excel(EXCEL_PATH)
        # 清洗台账SN用于匹配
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

    # 3. 识别所有照片（存储识别结果）
    print("[3/5] 开始AI识别照片...\n")
    photo_result_list = []  # 所有照片识别结果
    fake_photo_list = []   # 作假照片列表（单独生成报告）

    for idx, photo_name in enumerate(photo_files, 1):
        photo_path = os.path.join(PHOTO_DIR, photo_name)
        print(f"🔹 处理 {idx}/{len(photo_files)} | 照片：{photo_name}")

        # 识别真实性 + 作假原因
        is_real, fake_reason = check_photo_real_and_reason(photo_path)
        # 识别SN码
        sn_result = get_sn(photo_path)
        
        # 匹配台账
        match_sn = []
        if sn_result:
            match_sn = [sn for sn in sn_result.split(",") if sn in sn_set]
        
        match_status = "✅ 匹配" if match_sn else ("❌ 不匹配" if sn_result else "🟡 未识别SN")
        print(f"   照片真实性：{'真实' if is_real else '虚假'} | 原因：{fake_reason}")
        print(f"   识别SN：{sn_result if sn_result else '未识别'} | 匹配状态：{match_status}\n")

        # 存储结果
        photo_result = {
            "照片名称": photo_name,
            "是否真实": "是" if is_real else "否",
            "作假原因": fake_reason,
            "识别SN码": sn_result,
            "匹配台账SN": ",".join(match_sn),
            "匹配状态": match_status
        }
        photo_result_list.append(photo_result)

        # 收集作假照片
        if not is_real:
            fake_photo_list.append({
                "作假照片文件名": photo_name,
                "作假原因": fake_reason
            })

    # 4. 生成【主报告：台账原始格式 + 检查结果】
    print("[4/5] 生成主报告（台账格式+检查结果）...")
    # 复制台账原始数据，追加检查列
    final_report_df = tai_zhang_df.copy()
    # 匹配照片识别结果
    final_report_df["识别SN码"] = ""
    final_report_df["照片名称"] = ""
    final_report_df["是否真实"] = ""
    final_report_df["作假原因"] = ""
    final_report_df["匹配状态"] = ""

    for _, photo in enumerate(photo_result_list):
        sn_str = photo["识别SN码"]
        if not sn_str:
            continue
        sn_list = sn_str.split(",")
        for sn in sn_list:
            mask = final_report_df["清洗SN"] == sn
            final_report_df.loc[mask, "识别SN码"] = sn_str
            final_report_df.loc[mask, "照片名称"] = photo["照片名称"]
            final_report_df.loc[mask, "是否真实"] = photo["是否真实"]
            final_report_df.loc[mask, "作假原因"] = photo["作假原因"]
            final_report_df.loc[mask, "匹配状态"] = photo["匹配状态"]

    # 删除中间清洗列，保持台账原始格式
    if "清洗SN" in final_report_df.columns:
        final_report_df = final_report_df.drop(columns=["清洗SN"])

    # 5. 生成【作假照片独立报告】
    print("[5/5] 生成作假照片独立报告...")
    fake_report_df = pd.DataFrame(fake_photo_list)

    # 保存文件
    time_str = datetime.now().strftime('%Y%m%d%H%M%S')
    # 主报告（台账格式）
    main_report = f"设备核查主报告_台账格式_{time_str}.xlsx"
    final_report_df.to_excel(main_report, index=False)
    # 作假报告
    fake_report = f"疑似作假照片清单_{time_str}.xlsx"
    if not fake_photo_list:
        fake_photo_list.append({"作假照片文件名": "无", "作假原因": "无作假照片"})
        fake_report_df = pd.DataFrame(fake_photo_list)
    fake_report_df.to_excel(fake_report, index=False)

    # 完成提示
    print("\n" + "="*80)
    print(f"🎉 全部完成！")
    print(f"📄 主报告（台账格式）：{main_report}")
    print(f"📄 作假照片清单：{fake_report}")
    print("="*80)

if __name__ == "__main__":
    main()