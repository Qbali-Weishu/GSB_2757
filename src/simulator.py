import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import random
import uuid

from src.config import DEFAULT_ISSUE_TYPES

# 检查 openpyxl 依赖
try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False


def _check_openpyxl_available() -> bool:
    """
    检查 openpyxl 是否可用
    
    Returns:
        True 表示可用，False 表示不可用
    """
    global OPENPYXL_AVAILABLE
    if not OPENPYXL_AVAILABLE:
        print("\n错误: 保存 Excel 文件需要安装 openpyxl 库。")
        print("请运行以下命令安装:")
        print("  pip install openpyxl")
        print("或:")
        print("  pip install -r requirements.txt")
        return False
    return True


class TicketSimulator:
    """工单数据模拟器"""
    
    def __init__(self):
        """初始化模拟器"""
        self.issue_templates = self._generate_issue_templates()
        self.products = [
            "电商平台",
            "移动APP",
            "支付系统",
            "会员系统",
            "物流服务",
            "客服系统",
            "数据分析平台"
        ]
        
    def _generate_issue_templates(self) -> Dict[str, List[str]]:
        """
        生成问题描述模板
        
        Returns:
            问题类型到描述模板的映射
        """
        templates = {
            "支付问题": [
                "用户在支付订单时遇到支付失败的问题，尝试了多次都无法完成支付。",
                "用户反映扣款成功但订单状态未更新，显示未支付。",
                "用户使用支付宝支付时提示支付超时，请检查网络连接。",
                "用户申请退款后，退款金额未按时到账，已经过去3天了。",
                "用户在使用微信支付时遇到系统错误，无法完成付款。",
                "用户反映订单支付后，账户余额被扣减了两次。",
                "用户尝试使用银联支付，但页面一直加载中，无法跳转。"
            ],
            "登录问题": [
                "用户无法登录账号，输入正确的密码后仍然提示登录失败。",
                "用户忘记了登录密码，尝试找回密码但收不到验证码。",
                "用户登录时一直提示验证码错误，多次尝试都无法通过。",
                "用户账号被锁定，无法登录系统，需要解锁。",
                "用户使用手机号登录，但收不到短信验证码。",
                "用户登录后很快就自动退出，需要重新登录。",
                "用户在APP上登录时一直显示加载中，无法进入系统。"
            ],
            "功能故障": [
                "用户反映某功能无法使用，点击后没有任何反应。",
                "系统报错：操作失败，请稍后重试。用户多次尝试都无法完成。",
                "用户打开页面时显示空白，无法加载任何内容。",
                "APP在使用过程中突然崩溃，需要重新打开。",
                "用户反映页面加载速度非常慢，等待很久都无法显示。",
                "用户提交表单时提示操作异常，数据无法保存。",
                "系统无响应，用户操作后页面没有任何变化。"
            ],
            "账户问题": [
                "用户查询账户余额显示异常，与实际不符。",
                "用户积分无法使用，系统提示积分不足或已过期。",
                "用户绑定的手机号无法解绑，需要客服协助。",
                "用户会员权益无法正常使用，显示会员已过期。",
                "用户账户被冻结，无法进行任何操作。",
                "用户积分明细显示异常，有积分丢失的情况。",
                "用户尝试修改绑定邮箱，但收不到验证邮件。"
            ],
            "产品咨询": [
                "用户咨询某功能如何使用，需要详细的操作指导。",
                "用户询问产品的最新功能，希望了解如何使用。",
                "用户对产品某个功能有疑问，需要客服解答。",
                "用户咨询会员权益有哪些，希望了解详细信息。",
                "用户询问如何开通某项服务，需要操作步骤。",
                "用户对产品使用方法不太清楚，需要帮助。",
                "用户咨询产品更新内容，想了解新功能。"
            ],
            "服务投诉": [
                "用户对客服服务态度不满意，投诉处理人员态度差。",
                "用户反映问题处理速度太慢，等待很久都没有回复。",
                "用户对产品体验非常不满，给出差评。",
                "用户投诉客服效率低，问题无法得到及时解决。",
                "用户对服务质量不满意，要求投诉并退款。",
                "用户反映多次联系客服都没有得到有效回复。",
                "用户对客服的专业能力表示质疑，投诉处理不当。"
            ],
            "物流问题": [
                "用户查询物流信息显示异常，包裹位置不明确。",
                "用户反映快递延迟，已经超过预计送达时间。",
                "用户未收到包裹，但物流显示已签收。",
                "用户反映快递包装损坏，担心商品有问题。",
                "用户查询不到物流信息，显示暂无物流轨迹。",
                "用户反映快递员服务态度差，配送时未联系用户。",
                "用户希望更改收货地址，但订单已发货。"
            ],
            "退换货问题": [
                "用户申请退货，但审核一直未通过，等待处理。",
                "用户希望换货，但系统提示无法操作，需要客服协助。",
                "用户申请退款后，退款进度显示异常，查询不到。",
                "用户反映售后处理太慢，已经提交申请多天没有回复。",
                "用户退货申请被拒绝，希望了解原因并重新申请。",
                "用户换货后收到的商品仍有问题，需要再次处理。",
                "用户申请退款后，系统显示处理中但迟迟不到账。"
            ],
            "其他问题": [
                "用户有一些其他问题需要咨询，希望得到帮助。",
                "用户反映的问题比较特殊，需要进一步核实。",
                "用户有一些建议和意见，希望反馈给相关部门。",
                "用户的问题无法归类到现有类型，需要单独处理。"
            ]
        }
        
        return templates
    
    def generate_tickets(self,
                        count: int = 1000,
                        start_date: Optional[str] = None,
                        end_date: Optional[str] = None,
                        include_product: bool = True,
                        add_trend: bool = True) -> pd.DataFrame:
        """
        生成模拟工单数据
        
        Args:
            count: 生成工单数量
            start_date: 开始日期（格式：YYYY-MM-DD）
            end_date: 结束日期（格式：YYYY-MM-DD）
            include_product: 是否包含产品信息
            add_trend: 是否添加趋势变化（用于测试预警功能）
            
        Returns:
            模拟工单数据 DataFrame
        """
        # 设置日期范围
        if end_date is None:
            end_date = datetime.now()
        else:
            end_date = datetime.strptime(end_date, '%Y-%m-%d')
        
        if start_date is None:
            start_date = end_date - timedelta(days=60)  # 默认2个月数据
        else:
            start_date = datetime.strptime(start_date, '%Y-%m-%d')
        
        # 计算日期范围
        date_range = end_date - start_date
        total_days = date_range.days
        
        # 生成工单数据
        tickets = []
        
        # 定义问题类型权重（模拟真实分布）
        type_weights = {
            "支付问题": 0.15,
            "登录问题": 0.12,
            "功能故障": 0.18,
            "账户问题": 0.10,
            "产品咨询": 0.15,
            "服务投诉": 0.08,
            "物流问题": 0.10,
            "退换货问题": 0.10,
            "其他问题": 0.02
        }
        
        # 如果需要添加趋势，调整某些类型的权重随时间变化
        trend_types = []
        if add_trend:
            # 随机选择2-3个问题类型添加上升趋势
            all_types = list(type_weights.keys())
            all_types.remove("其他问题")
            trend_types = random.sample(all_types, min(3, len(all_types)))
        
        for i in range(count):
            # 生成随机日期
            random_days = random.randint(0, total_days)
            ticket_date = start_date + timedelta(days=random_days)
            
            # 计算日期在范围内的位置（0-1）
            date_position = random_days / total_days if total_days > 0 else 0
            
            # 根据趋势调整权重
            current_weights = type_weights.copy()
            if add_trend and trend_types:
                # 对趋势类型，后期权重增加
                for trend_type in trend_types:
                    # 后期权重增加50%-200%
                    increase_factor = 1 + date_position * random.uniform(0.5, 2.0)
                    current_weights[trend_type] *= increase_factor
                
                # 重新归一化权重
                total_weight = sum(current_weights.values())
                for issue_type in current_weights:
                    current_weights[issue_type] /= total_weight
            
            # 根据权重选择问题类型
            issue_type = random.choices(
                list(current_weights.keys()),
                weights=list(current_weights.values()),
                k=1
            )[0]
            
            # 选择问题描述
            templates = self.issue_templates.get(issue_type, [])
            if templates:
                description = random.choice(templates)
            else:
                description = f"用户反映{issue_type}相关问题"
            
            # 生成工单（使用完整UUID确保唯一性，避免撞车）
            ticket_id = str(uuid.uuid4())  # 完整UUID，如：550e8400-e29b-41d4-a716-446655440000
            ticket = {
                "工单ID": f"TK{ticket_id.upper()}",
                "日期": ticket_date.strftime('%Y-%m-%d %H:%M:%S'),
                "问题描述": description,
                "问题类型": issue_type
            }
            
            # 添加产品信息
            if include_product:
                # 根据问题类型关联产品
                product_weights = {}
                for product in self.products:
                    # 某些产品和问题类型更相关
                    if issue_type == "支付问题" and product in ["支付系统", "电商平台", "移动APP"]:
                        product_weights[product] = 0.3
                    elif issue_type == "登录问题" and product in ["移动APP", "电商平台"]:
                        product_weights[product] = 0.3
                    elif issue_type == "物流问题" and product in ["物流服务", "电商平台"]:
                        product_weights[product] = 0.35
                    elif issue_type == "账户问题" and product in ["会员系统", "电商平台"]:
                        product_weights[product] = 0.3
                    else:
                        product_weights[product] = 0.1
                
                # 归一化
                total_product_weight = sum(product_weights.values())
                for product in product_weights:
                    product_weights[product] /= total_product_weight
                
                selected_product = random.choices(
                    list(product_weights.keys()),
                    weights=list(product_weights.values()),
                    k=1
                )[0]
                
                ticket["产品"] = selected_product
            
            tickets.append(ticket)
        
        # 转换为 DataFrame
        df = pd.DataFrame(tickets)
        
        # 按日期排序
        df['日期'] = pd.to_datetime(df['日期'])
        df = df.sort_values(by='日期').reset_index(drop=True)
        
        return df
    
    def generate_to_file(self,
                        file_path: str,
                        count: int = 1000,
                        start_date: Optional[str] = None,
                        end_date: Optional[str] = None,
                        include_product: bool = True,
                        add_trend: bool = True) -> None:
        """
        生成模拟工单数据并保存到文件
        
        Args:
            file_path: 输出文件路径（支持 .csv, .xlsx, .json）
            count: 生成工单数量
            start_date: 开始日期
            end_date: 结束日期
            include_product: 是否包含产品信息
            add_trend: 是否添加趋势变化
        """
        df = self.generate_tickets(
            count=count,
            start_date=start_date,
            end_date=end_date,
            include_product=include_product,
            add_trend=add_trend
        )
        
        # 根据文件扩展名保存
        file_ext = file_path.lower()
        
        if file_ext.endswith('.csv'):
            df.to_csv(file_path, index=False, encoding='utf-8-sig')
        elif file_ext.endswith('.xlsx'):
            # 检查 openpyxl 依赖
            if not _check_openpyxl_available():
                print("\n无法保存 Excel 文件，操作已取消。")
                return
            df.to_excel(file_path, index=False)
        elif file_ext.endswith('.json'):
            df.to_json(file_path, orient='records', force_ascii=False, indent=2)
        else:
            raise ValueError(f"不支持的文件格式: {file_path}。支持 .csv, .xlsx, .json")
        
        print(f"成功生成 {len(df)} 条模拟工单数据，已保存到: {file_path}")
