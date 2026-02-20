#!/usr/bin/env python3
"""
飞书多维表格数据获取工具
用途：自动从飞书多维表格获取订单数据
"""

import requests
import json
import sys
from datetime import datetime

class FeishuBitableFetcher:
    def __init__(self, app_id, app_secret):
        self.app_id = app_id
        self.app_secret = app_secret
        self.access_token = None
        self.token_expire_time = None
    
    def get_access_token(self):
        """获取访问令牌（有效期2小时）"""
        if self.access_token and self.token_expire_time:
            # 检查 token 是否还有效（提前5分钟刷新）
            import time
            if time.time() < self.token_expire_time - 300:
                return self.access_token
        
        url = "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal"
        headers = {"Content-Type": "application/json; charset=utf-8"}
        data = {
            "app_id": self.app_id,
            "app_secret": self.app_secret
        }
        
        print("正在获取访问令牌...")
        response = requests.post(url, headers=headers, json=data)
        
        if response.status_code != 200:
            print(f"❌ 获取令牌失败: HTTP {response.status_code}")
            print(response.text)
            return None
        
        result = response.json()
        if result.get("code") != 0:
            print(f"❌ 获取令牌失败: {result.get('msg')}")
            return None
        
        self.access_token = result.get("tenant_access_token")
        import time
        self.token_expire_time = time.time() + result.get("expire", 7200)
        
        print("✅ 访问令牌获取成功")
        return self.access_token
    
    def fetch_records(self, app_token, table_id, page_size=500, timeout=30):
        """获取多维表格记录（自动处理分页）"""
        access_token = self.get_access_token()
        if not access_token:
            return None
        
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records/search"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=utf-8"
        }
        
        all_records = []
        page_token = None
        page_num = 1
        
        while True:
            data = {"page_size": page_size}
            if page_token:
                data["page_token"] = page_token
            
            try:
                print(f"正在获取第 {page_num} 页数据...", end=" ", flush=True)
                response = requests.post(url, headers=headers, json=data, timeout=timeout)
                
                if response.status_code != 200:
                    print(f"\n❌ 获取数据失败: HTTP {response.status_code}")
                    print(response.text)
                    return None
                
                result = response.json()
                if result.get("code") != 0:
                    print(f"\n❌ 获取数据失败: {result.get('msg')}")
                    return None
                
                items = result.get("data", {}).get("items", [])
                all_records.extend(items)
                print(f"✅ {len(items)} 条记录")
                
                has_more = result.get("data", {}).get("has_more", False)
                page_token = result.get("data", {}).get("page_token")
                
                if not has_more:
                    break
                
                page_num += 1
                
            except requests.Timeout:
                print(f"\n⚠️  第 {page_num} 页请求超时，跳过")
                break
            except Exception as e:
                print(f"\n❌ 第 {page_num} 页请求异常: {e}")
                return None
        
        print(f"✅ 总共获取 {len(all_records)} 条记录\n")
        return all_records
    
    def get_table_fields(self, app_token, table_id):
        """获取表格字段信息"""
        access_token = self.get_access_token()
        if not access_token:
            return None
        
        url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields"
        headers = {"Authorization": f"Bearer {access_token}"}
        
        print("正在获取表格字段信息...")
        response = requests.get(url, headers=headers)
        
        if response.status_code != 200:
            print(f"❌ 获取字段失败: HTTP {response.status_code}")
            return None
        
        result = response.json()
        if result.get("code") != 0:
            print(f"❌ 获取字段失败: {result.get('msg')}")
            return None
        
        fields = result.get("data", {}).get("items", [])
        print(f"✅ 获取到 {len(fields)} 个字段")
        return fields


def extract_text_from_rich_text(value):
    """从飞书富文本格式提取纯文本"""
    if isinstance(value, list):
        texts = []
        for item in value:
            if isinstance(item, dict) and 'text' in item:
                texts.append(item['text'])
        return ''.join(texts) if texts else None
    return value

def main():
    # 配置信息
    APP_ID = "cli_a9a511fe9ab85bd7"
    APP_SECRET = "YSPJWSp84cRsMYyGPZsGNv0LMXhaB7NI"
    
    # 青甜订单表
    APP_TOKEN = "HIceb474aaf0cCshM2fcUAOonfd"
    ORDER_TABLE_ID = "tblpmLzponlclf0H"
    CUSTOMER_TABLE_ID = "tblQ6b519IzFRYPs"
    
    # 创建获取器
    fetcher = FeishuBitableFetcher(APP_ID, APP_SECRET)
    
    # 第一步：获取客户表数据（限制最多 2 页避免死循环）
    print("=" * 50)
    print("📋 第一步：获取客户表数据（最多 2 页）")
    print("=" * 50)
    
    # 手动获取客户表数据（最多 5 页，约 2500 条记录）
    access_token = fetcher.get_access_token()
    url = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{CUSTOMER_TABLE_ID}/records/search"
    headers = {"Authorization": f"Bearer {access_token}", "Content-Type": "application/json"}
    
    customer_records = []
    page_token = None
    max_pages = 1  # 飞书 API 分页有 bug，只能获取第 1 页（后续页数据重复）
    
    for page in range(1, max_pages + 1):
        data = {"page_size": 500}
        if page_token:
            data["page_token"] = page_token
        
        print(f"正在获取第 {page} 页数据...", end=" ", flush=True)
        try:
            response = requests.post(url, headers=headers, json=data, timeout=30)
            result = response.json()
            
            if result.get("code") == 0:
                items = result.get("data", {}).get("items", [])
                customer_records.extend(items)
                print(f"✅ {len(items)} 条记录")
                
                # 保存 page_token 用于下一页
                has_more = result.get("data", {}).get("has_more", False)
                page_token = result.get("data", {}).get("page_token")
                
                if not has_more:
                    break
            else:
                print(f"\n❌ 获取失败: {result.get('msg')}")
                break
        except Exception as e:
            print(f"\n⚠️  第 {page} 页请求异常: {e}")
            break
    
    # 构建客户映射表 (record_id -> 客户名称)
    customer_map = {}
    if customer_records:
        print(f"\n📌 实际获取的客户记录数: {len(customer_records)} 条")
        for record in customer_records:
            record_id = record.get('record_id')
            fields = record.get('fields', {})
            # 解析客户名称（可能是富文本格式）
            customer_name_raw = fields.get('客户名称')
            customer_name = extract_text_from_rich_text(customer_name_raw) or '未知客户'
            customer_map[record_id] = customer_name
        
        print(f"✅ 已建立客户映射表，共 {len(customer_map)} 个客户\n")
    
    # 第二步：获取订单表字段和记录
    print("\n" + "=" * 50)
    print("📋 第二步：获取订单表数据")
    print("=" * 50)
    fields = fetcher.get_table_fields(APP_TOKEN, ORDER_TABLE_ID)
    if fields:
        print("\n📋 订单表字段列表：")
        for field in fields:
            print(f"  - {field.get('field_name')} ({field.get('type')})")
    
    # 获取所有订单记录
    print("\n" + "="*50)
    records = fetcher.fetch_records(APP_TOKEN, ORDER_TABLE_ID)
    
    if records:
        # 第三步：将客户名称添加到订单记录中，并单独获取未知客户信息
        missing_customer_ids = []
        for record in records:
            link_ids = record.get('fields', {}).get('关联客户', {}).get('link_record_ids', [])
            for link_id in link_ids:
                if link_id not in customer_map:
                    missing_customer_ids.append(link_id)
        
        # 对于缺失的客户，单独获取
        if missing_customer_ids:
            print(f"\n📌 发现 {len(missing_customer_ids)} 个客户不在前500条中，单独获取...")
            url_record = f"https://open.feishu.cn/open-apis/bitable/v1/apps/{APP_TOKEN}/tables/{CUSTOMER_TABLE_ID}/records"
            for customer_id in missing_customer_ids:
                try:
                    response = requests.get(f"{url_record}/{customer_id}", headers=headers, timeout=10)
                    result = response.json()
                    if result.get("code") == 0:
                        fields = result.get("data", {}).get("record", {}).get("fields", {})
                        customer_name_raw = fields.get('客户名称')
                        customer_name = extract_text_from_rich_text(customer_name_raw) or f'未知客户({customer_id})'
                        customer_map[customer_id] = customer_name
                        print(f"  ✅ {customer_id}: {customer_name}")
                except Exception as e:
                    print(f"  ⚠️  获取 {customer_id} 失败: {e}")
        
        # 添加客户名称到订单记录
        for record in records:
            link_ids = record.get('fields', {}).get('关联客户', {}).get('link_record_ids', [])
            customer_names = []
            for link_id in link_ids:
                customer_name = customer_map.get(link_id, f'未知客户({link_id})')
                customer_names.append(customer_name)
            
            # 添加客户名称字段（用于方便查看）
            record['fields']['客户名称'] = customer_names
        
        # 保存到 JSON 文件
        output_file = f"feishu_orders_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump({
                "fetch_time": datetime.now().isoformat(),
                "total_records": len(records),
                "total_customers": len(customer_map),
                "fields": fields,
                "customer_map": customer_map,
                "records": records
            }, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ 数据已保存到: {output_file}")
        
        # 显示前3条记录示例（带客户名称）
        print("\n📊 前3条订单记录（含客户名称）：")
        for i, record in enumerate(records[:3], 1):
            fields = record.get('fields', {})
            print(f"\n订单 {i}:")
            print(f"  订单编号: {fields.get('订单编号')}")
            print(f"  客户名称: {fields.get('客户名称')}")
            print(f"  购买产品: {fields.get('购买产品')}")
            print(f"  成交金额: {fields.get('成交金额')}")
            print(f"  主要销售: {[s.get('name') for s in fields.get('主要销售', [])]}")
            if fields.get('协助销售'):
                print(f"  协助销售: {[s.get('name') for s in fields.get('协助销售', [])]}")
        
        return output_file
    
    return None


if __name__ == "__main__":
    output_file = main()
    if output_file:
        print(f"\n🎉 数据获取成功！文件: {output_file}")
    else:
        print("\n❌ 数据获取失败")
        sys.exit(1)
