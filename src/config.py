import os
from typing import Dict, List, Optional

# 预设问题类型和关键词配置
DEFAULT_ISSUE_TYPES: Dict[str, List[str]] = {
    "支付问题": [
        "支付", "付款", "扣款", "退款", "订单支付", "支付失败", "支付超时",
        "支付宝", "微信支付", "银联支付", "支付异常", "支付错误", "无法支付"
    ],
    "登录问题": [
        "登录", "登陆", "无法登录", "登录失败", "验证码", "密码", "账号",
        "登录超时", "登录异常", "忘记密码", "找回密码", "账号锁定", "登录失败"
    ],
    "功能故障": [
        "无法使用", "功能异常", "功能故障", "报错", "错误", "崩溃", "闪退",
        "打不开", "加载失败", "加载异常", "无法加载", "页面空白", "页面加载",
        "操作失败", "操作异常", "无响应", "卡死", "冻结"
    ],
    "账户问题": [
        "账户", "账号", "余额", "积分", "会员", "绑定", "解绑", "账户异常",
        "账户冻结", "账户锁定", "积分异常", "积分不足", "会员到期", "会员充值"
    ],
    "产品咨询": [
        "咨询", "询问", "了解", "怎么用", "如何使用", "使用方法", "功能介绍",
        "产品功能", "使用教程", "操作指南", "帮助", "疑问", "问题"
    ],
    "服务投诉": [
        "投诉", "不满", "差评", "不满意", "服务差", "态度差", "处理慢",
        "效率低", "体验差", "体验不好", "不满", "投诉建议"
    ],
    "物流问题": [
        "物流", "快递", "配送", "发货", "收货", "快递员", "物流延迟",
        "物流异常", "配送延迟", "没收到", "未收到", "快递丢失", "快递损坏"
    ],
    "退换货问题": [
        "退货", "换货", "退款", "退换货", "售后", "退货申请", "换货申请",
        "退款申请", "售后处理", "退货审核", "换货审核", "退款审核"
    ],
    "其他问题": []
}

# 默认输出配置
DEFAULT_OUTPUT_CONFIG = {
    "trend_period": "week",  # 趋势分析周期：week 或 month
    "alert_threshold": 0.3,  # 预警阈值：数量上升比例超过此值则预警
    "min_count_threshold": 5,  # 预警最小数量：低于此值不预警
    "top_n": 10,  # 显示前N个问题类型
}

# 支持的文件格式
SUPPORTED_FORMATS = [".csv", ".xlsx", ".xls", ".json"]

# 默认日期列名
DEFAULT_DATE_COLUMNS = ["日期", "时间", "创建时间", "工单时间", "提交时间", "date", "time", "created_at"]

# 默认描述列名
DEFAULT_DESC_COLUMNS = ["问题描述", "描述", "内容", "详情", "反馈内容", "用户反馈", "description", "content", "feedback"]

# 默认产品列名
DEFAULT_PRODUCT_COLUMNS = ["产品", "产品名称", "产品类型", "product", "product_name"]

def get_issue_types(custom_config: Optional[str] = None) -> Dict[str, List[str]]:
    """
    获取问题类型配置
    
    Args:
        custom_config: 自定义配置文件路径
        
    Returns:
        问题类型配置字典
    """
    if custom_config and os.path.exists(custom_config):
        import json
        with open(custom_config, 'r', encoding='utf-8') as f:
            custom_types = json.load(f)
            # 合并默认配置和自定义配置
            result = DEFAULT_ISSUE_TYPES.copy()
            for issue_type, keywords in custom_types.items():
                if issue_type in result:
                    result[issue_type].extend(keywords)
                    result[issue_type] = list(set(result[issue_type]))
                else:
                    result[issue_type] = keywords
            return result
    return DEFAULT_ISSUE_TYPES
