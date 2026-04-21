import os
import json
import sys
from typing import Dict, List, Optional


def get_user_config_path() -> str:
    """
    获取用户配置文件的系统标准路径
    
    根据不同操作系统返回标准配置目录：
    - macOS: ~/Library/Application Support/TicketAnalyzer/user_keywords.json
    - Linux: ~/.config/ticketanalyzer/user_keywords.json
    - Windows: %APPDATA%/TicketAnalyzer/user_keywords.json
    
    Returns:
        用户配置文件的完整路径
    """
    app_name = "TicketAnalyzer"
    
    if sys.platform == "darwin":  # macOS
        config_dir = os.path.expanduser("~/Library/Application Support")
        app_dir = os.path.join(config_dir, app_name)
    elif sys.platform == "win32":  # Windows
        config_dir = os.environ.get("APPDATA", os.path.expanduser("~"))
        app_dir = os.path.join(config_dir, app_name)
    else:  # Linux 及其他
        config_dir = os.path.expanduser("~/.config")
        app_dir = os.path.join(config_dir, app_name.lower())
    
    # 确保目录存在
    os.makedirs(app_dir, exist_ok=True)
    
    return os.path.join(app_dir, "user_keywords.json")


# 用户配置文件路径（用户自定义关键词保存位置）
USER_CONFIG_PATH = get_user_config_path()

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
        "账户", "账号", "余额", "积分", "绑定", "解绑", "账户异常",
        "账户冻结", "账户锁定", "积分异常", "积分不足", "会员到期", "会员充值",
        "账户余额", "账户积分", "账户绑定", "账户锁定", "账户异常"
    ],
    "产品咨询": [
        "咨询", "询问", "了解", "怎么用", "如何使用", "使用方法", "功能介绍",
        "产品功能", "使用教程", "操作指南", "帮助", "疑问", 
        "会员权益", "如何开通", "怎么开通", "有哪些", "是什么",
        "咨询会员", "了解会员", "询问会员", "咨询功能", "了解功能"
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

# 问题类型优先级（用于解决关键词冲突时的优先级）
# 优先级高的类型优先匹配
ISSUE_TYPE_PRIORITY: Dict[str, int] = {
    "产品咨询": 10,    # 最高优先级，咨询类优先匹配
    "服务投诉": 9,
    "退换货问题": 8,
    "物流问题": 7,
    "支付问题": 6,
    "登录问题": 5,
    "功能故障": 4,
    "账户问题": 3,
    "其他问题": 1
}

# 周起始日映射（用于 pd.Grouper）
# W-MON = 周一开始，W-SUN = 周日开始
WEEK_START_DAYS = {
    "monday": "W-MON",     # 周一
    "mon": "W-MON",
    "tuesday": "W-TUE",    # 周二
    "tue": "W-TUE",
    "wednesday": "W-WED",  # 周三
    "wed": "W-WED",
    "thursday": "W-THU",   # 周四
    "thu": "W-THU",
    "friday": "W-FRI",     # 周五
    "fri": "W-FRI",
    "saturday": "W-SAT",   # 周六
    "sat": "W-SAT",
    "sunday": "W-SUN",     # 周日
    "sun": "W-SUN",
}

# 默认输出配置
DEFAULT_OUTPUT_CONFIG = {
    "trend_period": "week",  # 趋势分析周期：week 或 month
    "week_start": "monday",  # 周起始日：默认周一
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
    result = DEFAULT_ISSUE_TYPES.copy()
    
    # 首先加载用户配置（如果存在）
    if os.path.exists(USER_CONFIG_PATH):
        try:
            with open(USER_CONFIG_PATH, 'r', encoding='utf-8') as f:
                user_types = json.load(f)
                # 合并用户配置
                for issue_type, keywords in user_types.items():
                    if issue_type in result:
                        existing = set(result[issue_type])
                        existing.update(keywords)
                        result[issue_type] = list(existing)
                    else:
                        result[issue_type] = keywords
        except Exception as e:
            print(f"警告: 加载用户配置失败: {e}")
    
    # 然后加载指定的自定义配置（如果有）
    if custom_config and os.path.exists(custom_config):
        try:
            with open(custom_config, 'r', encoding='utf-8') as f:
                custom_types = json.load(f)
                # 合并自定义配置
                for issue_type, keywords in custom_types.items():
                    if issue_type in result:
                        existing = set(result[issue_type])
                        existing.update(keywords)
                        result[issue_type] = list(existing)
                    else:
                        result[issue_type] = keywords
        except Exception as e:
            print(f"警告: 加载自定义配置失败: {e}")
    
    return result


def save_user_keywords(issue_type: str, keywords: List[str]) -> bool:
    """
    保存用户自定义关键词到配置文件
    
    Args:
        issue_type: 问题类型
        keywords: 要添加的关键词列表
        
    Returns:
        是否保存成功
    """
    try:
        # 加载现有配置
        user_config = {}
        if os.path.exists(USER_CONFIG_PATH):
            with open(USER_CONFIG_PATH, 'r', encoding='utf-8') as f:
                user_config = json.load(f)
        
        # 添加关键词
        if issue_type not in user_config:
            user_config[issue_type] = []
        
        # 去重
        existing = set(user_config[issue_type])
        existing.update(keywords)
        user_config[issue_type] = list(existing)
        
        # 保存
        with open(USER_CONFIG_PATH, 'w', encoding='utf-8') as f:
            json.dump(user_config, f, ensure_ascii=False, indent=2)
        
        return True
    except Exception as e:
        print(f"保存用户配置失败: {e}")
        return False


def load_user_keywords() -> Dict[str, List[str]]:
    """
    加载用户自定义关键词
    
    Returns:
        用户自定义关键词字典
    """
    if not os.path.exists(USER_CONFIG_PATH):
        return {}
    
    try:
        with open(USER_CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        print(f"加载用户配置失败: {e}")
        return {}
