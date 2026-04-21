import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
import re

from src.config import (
    DEFAULT_ISSUE_TYPES, 
    get_issue_types, 
    ISSUE_TYPE_PRIORITY,
    save_user_keywords
)


class TicketClassifier:
    """工单自动分类器"""
    
    def __init__(self, custom_config: Optional[str] = None):
        """
        初始化分类器
        
        Args:
            custom_config: 自定义问题类型配置文件路径
        """
        self.issue_types = get_issue_types(custom_config)
        # 构建关键词到问题类型的映射（用于最长匹配）
        self.keyword_to_type: Dict[str, str] = {}
        self._build_keyword_mapping()
    
    def _build_keyword_mapping(self) -> None:
        """
        构建关键词到问题类型的映射
        处理关键词冲突：
        1. 优先使用更长的关键词
        2. 相同长度时，优先使用优先级更高的问题类型
        """
        self.keyword_to_type = {}
        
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
            # 只有当关键词不存在，或者已存在的关键词更短时，才更新
            if keyword_lower not in self.keyword_to_type:
                self.keyword_to_type[keyword_lower] = issue_type
            else:
                # 检查是否需要更新（相同长度时，优先级高的覆盖）
                existing_type = self.keyword_to_type[keyword_lower]
                existing_priority = ISSUE_TYPE_PRIORITY.get(existing_type, 1)
                if priority > existing_priority:
                    self.keyword_to_type[keyword_lower] = issue_type
    
    def classify_text(self, text: str) -> str:
        """
        对单条文本进行分类
        使用全局最长匹配策略：
        1. 找出所有匹配的关键词
        2. 选择最长的关键词
        3. 如果有多个相同长度的，选择优先级最高的
        
        Args:
            text: 问题描述文本
            
        Returns:
            分类结果（问题类型）
        """
        if not text or not isinstance(text, str):
            return "其他问题"
        
        text_lower = text.lower()
        
        # 找出所有匹配的关键词及其长度和优先级
        matched_keywords: List[Tuple[str, str, int, int]] = []  # (关键词, 类型, 长度, 优先级)
        
        for keyword, issue_type in self.keyword_to_type.items():
            if keyword in text_lower:
                priority = ISSUE_TYPE_PRIORITY.get(issue_type, 1)
                matched_keywords.append((keyword, issue_type, len(keyword), priority))
        
        if not matched_keywords:
            return "其他问题"
        
        # 按长度降序，优先级降序排序
        matched_keywords.sort(key=lambda x: (-x[2], -x[3]))
        
        # 返回最长匹配的类型
        return matched_keywords[0][1]
    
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
        
        # 重新构建关键词映射
        self._build_keyword_mapping()
        
        # 保存到用户配置文件
        if save_to_file and added_count > 0:
            return save_user_keywords(issue_type, keywords)
        
        return added_count > 0
    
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
            
            text_lower = text.lower()
            
            # 找出所有匹配的关键词
            matched_keywords: List[Tuple[str, int, int]] = []  # (关键词, 长度, 优先级)
            
            for keyword, issue_type in self.keyword_to_type.items():
                if keyword in text_lower:
                    priority = ISSUE_TYPE_PRIORITY.get(issue_type, 1)
                    matched_keywords.append((keyword, len(keyword), priority))
            
            if not matched_keywords:
                return ""
            
            # 按长度降序，优先级降序排序
            matched_keywords.sort(key=lambda x: (-x[1], -x[2]))
            
            return matched_keywords[0][0]
        
        df_copy["匹配关键词"] = df_copy[desc_column].apply(find_matched_keyword)
        
        return df_copy
