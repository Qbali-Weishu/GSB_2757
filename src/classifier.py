import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
import re
import os
import time

from src.config import (
    DEFAULT_ISSUE_TYPES, 
    get_issue_types, 
    ISSUE_TYPE_PRIORITY,
    save_user_keywords,
    USER_CONFIG_PATH
)


# 默认的自动reload检查间隔（秒）
# 避免每条记录都进行 stat 系统调用
DEFAULT_RELOAD_CHECK_INTERVAL = 1.0  # 1秒


class TicketClassifier:
    """工单自动分类器（优化版：使用正则预编译）"""
    
    def __init__(self, custom_config: Optional[str] = None, auto_reload: bool = True, 
                 reload_check_interval: float = DEFAULT_RELOAD_CHECK_INTERVAL):
        """
        初始化分类器
        
        Args:
            custom_config: 自定义问题类型配置文件路径
            auto_reload: 是否启用自动reload（检测用户配置文件变化）
            reload_check_interval: 自动reload的检查间隔（秒），避免每条记录都进行 stat 调用
        """
        self.custom_config = custom_config
        self.auto_reload = auto_reload
        self.reload_check_interval = reload_check_interval
        
        # 存储用户配置文件的最后修改时间
        self._user_config_mtime: Optional[float] = None
        
        # 上次检查配置文件的时间（用于缓存，避免频繁 stat 调用）
        self._last_check_time: float = 0.0
        
        # 初始化配置
        self.issue_types: Dict[str, List[str]] = {}
        self.keyword_to_type: Dict[str, str] = {}
        self._compiled_pattern: Optional[re.Pattern] = None
        self._keyword_info: Dict[str, Tuple[str, int, int]] = {}  # 关键词 -> (类型, 长度, 优先级)
        
        # 首次加载配置
        self._load_config()
    
    def _load_config(self) -> None:
        """
        加载配置并构建关键词映射和正则表达式
        """
        self.issue_types = get_issue_types(self.custom_config)
        self._build_keyword_mapping()
        self._build_regex_pattern()
        
        # 记录用户配置文件的修改时间
        if os.path.exists(USER_CONFIG_PATH):
            self._user_config_mtime = os.path.getmtime(USER_CONFIG_PATH)
    
    def _check_and_reload(self) -> None:
        """
        检查用户配置文件是否变化，如果变化则自动reload
        使用时间间隔缓存，避免每条记录都进行 stat 系统调用
        """
        if not self.auto_reload:
            return
        
        # 检查是否需要进行检查（时间间隔缓存）
        current_time = time.time()
        if current_time - self._last_check_time < self.reload_check_interval:
            return
        
        # 更新上次检查时间
        self._last_check_time = current_time
        
        # 检查用户配置文件是否存在且有变化
        if os.path.exists(USER_CONFIG_PATH):
            current_mtime = os.path.getmtime(USER_CONFIG_PATH)
            if self._user_config_mtime is None or current_mtime > self._user_config_mtime:
                self._load_config()
    
    def _build_keyword_mapping(self) -> None:
        """
        构建关键词到问题类型的映射
        处理关键词冲突：
        1. 优先使用更长的关键词
        2. 相同长度时，优先使用优先级更高的问题类型
        """
        self.keyword_to_type = {}
        self._keyword_info = {}
        
        # 收集所有关键词及其类型
        all_keywords: List[Tuple[str, str, int]] = []  # (关键词, 问题类型, 优先级)
        
        for issue_type, keywords in self.issue_types.items():
            if issue_type == "其他问题":
                continue
                
            priority = ISSUE_TYPE_PRIORITY.get(issue_type, 1)
            
            for keyword in keywords:
                if keyword:  # 跳过空关键词
                    all_keywords.append((keyword, issue_type, priority))
        
        # 按关键词长度降序，优先级降序排序
        # 这样在遍历时，更长的关键词、更高优先级的先处理
        all_keywords.sort(key=lambda x: (-len(x[0]), -x[2]))
        
        # 构建映射，确保不会被更短的关键词覆盖
        for keyword, issue_type, priority in all_keywords:
            keyword_lower = keyword.lower()
            keyword_len = len(keyword_lower)
            
            # 只有当关键词不存在，或者已存在的关键词更短时，才更新
            if keyword_lower not in self.keyword_to_type:
                self.keyword_to_type[keyword_lower] = issue_type
                self._keyword_info[keyword_lower] = (issue_type, keyword_len, priority)
            else:
                # 检查是否需要更新（相同长度时，优先级高的覆盖）
                existing_type = self.keyword_to_type[keyword_lower]
                existing_info = self._keyword_info.get(keyword_lower)
                if existing_info:
                    existing_len, existing_priority = existing_info[1], existing_info[2]
                    if keyword_len > existing_len:
                        # 更长的关键词覆盖
                        self.keyword_to_type[keyword_lower] = issue_type
                        self._keyword_info[keyword_lower] = (issue_type, keyword_len, priority)
                    elif keyword_len == existing_len and priority > existing_priority:
                        # 相同长度，更高优先级覆盖
                        self.keyword_to_type[keyword_lower] = issue_type
                        self._keyword_info[keyword_lower] = (issue_type, keyword_len, priority)
    
    def _build_regex_pattern(self) -> None:
        """
        构建预编译的正则表达式模式
        使用|连接所有关键词，按长度降序排列以确保最长匹配
        """
        if not self.keyword_to_type:
            self._compiled_pattern = None
            return
        
        # 按关键词长度降序排序，确保正则匹配时优先匹配更长的关键词
        sorted_keywords = sorted(
            self.keyword_to_type.keys(),
            key=lambda x: (-len(x), x)
        )
        
        # 使用re.escape转义关键词，防止特殊字符导致正则错误
        escaped_keywords = [re.escape(k) for k in sorted_keywords]
        
        # 构建正则模式，使用单词边界？不，中文不需要单词边界
        # 使用(?:...)非捕获组
        pattern = '|'.join(escaped_keywords)
        
        # 预编译正则，使用re.IGNORECASE忽略大小写
        self._compiled_pattern = re.compile(pattern, re.IGNORECASE)
    
    def classify_text(self, text: str) -> str:
        """
        对单条文本进行分类
        使用预编译正则表达式一次性找出所有匹配，然后选择最佳匹配
        
        Args:
            text: 问题描述文本
            
        Returns:
            分类结果（问题类型）
        """
        # 检查是否需要自动reload
        self._check_and_reload()
        
        if not text or not isinstance(text, str):
            return "其他问题"
        
        if not self._compiled_pattern:
            return "其他问题"
        
        text_lower = text.lower()
        
        # 使用正则找出所有匹配
        matches = list(self._compiled_pattern.finditer(text_lower))
        
        if not matches:
            return "其他问题"
        
        # 收集所有匹配的关键词信息
        matched_keywords: List[Tuple[str, str, int, int]] = []  # (关键词, 类型, 长度, 优先级)
        
        for match in matches:
            matched_keyword = match.group().lower()
            if matched_keyword in self._keyword_info:
                issue_type, length, priority = self._keyword_info[matched_keyword]
                matched_keywords.append((matched_keyword, issue_type, length, priority))
        
        if not matched_keywords:
            return "其他问题"
        
        # 去重（同一关键词可能匹配多次）
        unique_matches = {}
        for kw, it, ln, pr in matched_keywords:
            if kw not in unique_matches:
                unique_matches[kw] = (it, ln, pr)
        
        # 转换为列表并排序
        sorted_matches = sorted(
            unique_matches.items(),
            key=lambda x: (-x[1][1], -x[1][2])  # 按长度降序，优先级降序
        )
        
        # 返回最佳匹配的类型
        return sorted_matches[0][1][0]
    
    def classify_dataframe(self, 
                           df: pd.DataFrame, 
                           desc_column: str,
                           result_column: str = "问题类型") -> pd.DataFrame:
        """
        对 DataFrame 中的所有工单进行分类
        
        Args:
            df: 工单数据 DataFrame
            desc_column: 问题描述列名
            result_column: 分类结果列名
            
        Returns:
            添加了分类结果的 DataFrame
        """
        if df is None or desc_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的描述列: {desc_column}")
        
        # 复制 DataFrame 以避免修改原数据
        df_copy = df.copy()
        
        # 对每条记录进行分类
        df_copy[result_column] = df_copy[desc_column].apply(self.classify_text)
        
        return df_copy
    
    def get_classification_stats(self, 
                                  df: pd.DataFrame, 
                                  type_column: str = "问题类型") -> Dict[str, Any]:
        """
        获取分类统计信息
        
        Args:
            df: 已分类的工单数据 DataFrame
            type_column: 问题类型列名
            
        Returns:
            包含分类统计信息的字典
        """
        if df is None or type_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的类型列: {type_column}")
        
        total_count = len(df)
        type_counts = df[type_column].value_counts().to_dict()
        
        # 计算占比
        type_percentages = {}
        for issue_type, count in type_counts.items():
            percentage = (count / total_count * 100) if total_count > 0 else 0
            type_percentages[issue_type] = round(percentage, 2)
        
        return {
            "总记录数": total_count,
            "类型数量": len(type_counts),
            "各类型数量": type_counts,
            "各类型占比(%)": type_percentages
        }
    
    def get_issue_type_keywords(self) -> Dict[str, List[str]]:
        """
        获取所有问题类型及其关键词
        
        Returns:
            问题类型和关键词字典
        """
        return self.issue_types.copy()
    
    def add_custom_keywords(self, 
                             issue_type: str, 
                             keywords: List[str],
                             save_to_file: bool = True) -> bool:
        """
        为指定问题类型添加自定义关键词
        
        Args:
            issue_type: 问题类型
            keywords: 要添加的关键词列表
            save_to_file: 是否保存到用户配置文件
            
        Returns:
            是否成功
        """
        if issue_type not in self.issue_types:
            self.issue_types[issue_type] = []
        
        # 添加关键词并去重
        existing_keywords = self.issue_types[issue_type]
        added_count = 0
        
        for keyword in keywords:
            if keyword and keyword not in existing_keywords:
                existing_keywords.append(keyword)
                added_count += 1
        
        if added_count == 0:
            return False
        
        # 重新构建关键词映射和正则
        self._build_keyword_mapping()
        self._build_regex_pattern()
        
        # 保存到用户配置文件
        if save_to_file:
            return save_user_keywords(issue_type, keywords)
        
        return True
    
    def reload(self) -> None:
        """
        手动触发配置重载
        """
        self._load_config()
    
    def get_classification_details(self, 
                                    df: pd.DataFrame, 
                                    desc_column: str,
                                    type_column: str = "问题类型") -> pd.DataFrame:
        """
        获取分类详情，包括匹配的关键词
        
        Args:
            df: 工单数据 DataFrame
            desc_column: 问题描述列名
            type_column: 问题类型列名
            
        Returns:
            包含分类详情的 DataFrame
        """
        if df is None or desc_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的描述列: {desc_column}")
        
        df_copy = df.copy()
        
        def find_matched_keyword(text: str) -> str:
            if not text or not isinstance(text, str):
                return ""
            
            # 检查是否需要自动reload
            self._check_and_reload()
            
            if not self._compiled_pattern:
                return ""
            
            text_lower = text.lower()
            
            # 使用正则找出所有匹配
            matches = list(self._compiled_pattern.finditer(text_lower))
            
            if not matches:
                return ""
            
            # 收集所有匹配的关键词信息
            matched_keywords: List[Tuple[str, int, int]] = []  # (关键词, 长度, 优先级)
            
            for match in matches:
                matched_keyword = match.group().lower()
                if matched_keyword in self._keyword_info:
                    _, length, priority = self._keyword_info[matched_keyword]
                    matched_keywords.append((matched_keyword, length, priority))
            
            if not matched_keywords:
                return ""
            
            # 去重
            unique_matches = {}
            for kw, ln, pr in matched_keywords:
                if kw not in unique_matches:
                    unique_matches[kw] = (ln, pr)
            
            # 排序
            sorted_matches = sorted(
                unique_matches.items(),
                key=lambda x: (-x[1][0], -x[1][1])
            )
            
            return sorted_matches[0][0]
        
        df_copy["匹配关键词"] = df_copy[desc_column].apply(find_matched_keyword)
        
        return df_copy
