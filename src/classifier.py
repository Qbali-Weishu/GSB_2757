import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any
import re

from src.config import DEFAULT_ISSUE_TYPES, get_issue_types


class TicketClassifier:
    """工单自动分类器"""
    
    def __init__(self, custom_config: Optional[str] = None):
        """
        初始化分类器
        
        Args:
            custom_config: 自定义问题类型配置文件路径
        """
        self.issue_types = get_issue_types(custom_config)
        # 按关键词长度排序，优先匹配更长的关键词
        self.sorted_issue_types = self._sort_keywords_by_length()
    
    def _sort_keywords_by_length(self) -> Dict[str, List[str]]:
        """
        将关键词按长度排序，优先匹配更长的关键词
        
        Returns:
            排序后的问题类型字典
        """
        sorted_types = {}
        for issue_type, keywords in self.issue_types.items():
            # 按关键词长度降序排序
            sorted_keywords = sorted(keywords, key=lambda x: len(x), reverse=True)
            sorted_types[issue_type] = sorted_keywords
        return sorted_types
    
    def classify_text(self, text: str) -> str:
        """
        对单条文本进行分类
        
        Args:
            text: 问题描述文本
            
        Returns:
            分类结果（问题类型）
        """
        if not text or not isinstance(text, str):
            return "其他问题"
        
        text_lower = text.lower()
        
        # 按顺序检查每个问题类型的关键词
        for issue_type, keywords in self.sorted_issue_types.items():
            if issue_type == "其他问题":
                continue
                
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    return issue_type
        
        return "其他问题"
    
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
                             keywords: List[str]) -> None:
        """
        为指定问题类型添加自定义关键词
        
        Args:
            issue_type: 问题类型
            keywords: 要添加的关键词列表
        """
        if issue_type not in self.issue_types:
            self.issue_types[issue_type] = []
        
        # 添加关键词并去重
        existing_keywords = self.issue_types[issue_type]
        for keyword in keywords:
            if keyword not in existing_keywords:
                existing_keywords.append(keyword)
        
        # 重新排序
        self.sorted_issue_types = self._sort_keywords_by_length()
    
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
            for issue_type, keywords in self.sorted_issue_types.items():
                if issue_type == "其他问题":
                    continue
                    
                for keyword in keywords:
                    if keyword.lower() in text_lower:
                        return keyword
            return ""
        
        df_copy["匹配关键词"] = df_copy[desc_column].apply(find_matched_keyword)
        
        return df_copy
