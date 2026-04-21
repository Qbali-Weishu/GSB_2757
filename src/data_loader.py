import pandas as pd
import numpy as np
from typing import Optional, List, Dict, Any
from datetime import datetime
import os

from src.config import (
    SUPPORTED_FORMATS,
    DEFAULT_DATE_COLUMNS,
    DEFAULT_DESC_COLUMNS,
    DEFAULT_PRODUCT_COLUMNS
)


class DataLoader:
    """工单数据加载和预处理类"""
    
    def __init__(self, file_path: str, encoding: str = 'utf-8'):
        """
        初始化数据加载器
        
        Args:
            file_path: 工单数据文件路径
            encoding: 文件编码格式
        """
        self.file_path = file_path
        self.encoding = encoding
        self.df: Optional[pd.DataFrame] = None
        self.date_column: Optional[str] = None
        self.desc_column: Optional[str] = None
        self.product_column: Optional[str] = None
        
    def load(self) -> pd.DataFrame:
        """
        加载工单数据文件
        
        Returns:
            pandas DataFrame
        
        Raises:
            ValueError: 文件格式不支持或文件不存在
        """
        if not os.path.exists(self.file_path):
            raise ValueError(f"文件不存在: {self.file_path}")
        
        file_ext = os.path.splitext(self.file_path)[1].lower()
        
        if file_ext not in SUPPORTED_FORMATS:
            raise ValueError(
                f"不支持的文件格式: {file_ext}。"
                f"支持的格式: {', '.join(SUPPORTED_FORMATS)}"
            )
        
        try:
            if file_ext == '.csv':
                self.df = pd.read_csv(self.file_path, encoding=self.encoding)
            elif file_ext in ['.xlsx', '.xls']:
                self.df = pd.read_excel(self.file_path)
            elif file_ext == '.json':
                self.df = pd.read_json(self.file_path, encoding=self.encoding)
            
            return self.df
        except Exception as e:
            raise ValueError(f"加载文件失败: {e}")
    
    def identify_columns(self) -> Dict[str, Optional[str]]:
        """
        自动识别关键列（日期、问题描述、产品）
        
        Returns:
            包含识别到的列名字典
        """
        if self.df is None:
            raise ValueError("请先加载数据")
        
        columns = self.df.columns.tolist()
        
        # 识别日期列
        for col in columns:
            col_lower = col.lower()
            if col_lower in [c.lower() for c in DEFAULT_DATE_COLUMNS]:
                self.date_column = col
                break
        
        # 识别问题描述列
        for col in columns:
            col_lower = col.lower()
            if col_lower in [c.lower() for c in DEFAULT_DESC_COLUMNS]:
                self.desc_column = col
                break
        
        # 识别产品列
        for col in columns:
            col_lower = col.lower()
            if col_lower in [c.lower() for c in DEFAULT_PRODUCT_COLUMNS]:
                self.product_column = col
                break
        
        return {
            "date_column": self.date_column,
            "desc_column": self.desc_column,
            "product_column": self.product_column
        }
    
    def preprocess(self, 
                   date_column: Optional[str] = None,
                   desc_column: Optional[str] = None,
                   product_column: Optional[str] = None) -> pd.DataFrame:
        """
        数据预处理
        
        Args:
            date_column: 日期列名（可选，不指定则自动识别）
            desc_column: 问题描述列名（可选，不指定则自动识别）
            product_column: 产品列名（可选，不指定则自动识别）
        
        Returns:
            预处理后的 DataFrame
        """
        if self.df is None:
            raise ValueError("请先加载数据")
        
        # 使用指定的列名或自动识别
        self.date_column = date_column or self.date_column
        self.desc_column = desc_column or self.desc_column
        self.product_column = product_column or self.product_column
        
        # 如果没有识别到列名，自动识别
        if not all([self.date_column, self.desc_column]):
            self.identify_columns()
        
        # 处理日期列
        if self.date_column:
            try:
                self.df[self.date_column] = pd.to_datetime(
                    self.df[self.date_column], 
                    errors='coerce'
                )
                # 按日期排序
                self.df = self.df.sort_values(by=self.date_column).reset_index(drop=True)
            except Exception as e:
                print(f"警告: 日期列处理失败: {e}")
        
        # 处理问题描述列
        if self.desc_column:
            # 填充空值
            self.df[self.desc_column] = self.df[self.desc_column].fillna('')
            # 转换为字符串
            self.df[self.desc_column] = self.df[self.desc_column].astype(str)
        
        # 处理产品列
        if self.product_column:
            self.df[self.product_column] = self.df[self.product_column].fillna('未知产品')
        
        return self.df
    
    def get_basic_info(self) -> Dict[str, Any]:
        """
        获取数据基本信息
        
        Returns:
            包含数据基本信息的字典
        """
        if self.df is None:
            raise ValueError("请先加载数据")
        
        info = {
            "总记录数": len(self.df),
            "列数": len(self.df.columns),
            "列名": self.df.columns.tolist(),
            "识别的关键列": {
                "日期列": self.date_column,
                "问题描述列": self.desc_column,
                "产品列": self.product_column
            }
        }
        
        if self.date_column and not self.df[self.date_column].isna().all():
            info["日期范围"] = {
                "开始日期": self.df[self.date_column].min().strftime('%Y-%m-%d'),
                "结束日期": self.df[self.date_column].max().strftime('%Y-%m-%d')
            }
        
        if self.product_column:
            info["产品数量"] = self.df[self.product_column].nunique()
            info["产品列表"] = self.df[self.product_column].value_counts().index.tolist()
        
        return info
    
    def get_sample_data(self, n: int = 5) -> pd.DataFrame:
        """
        获取样本数据
        
        Args:
            n: 样本数量
        
        Returns:
            样本数据 DataFrame
        """
        if self.df is None:
            raise ValueError("请先加载数据")
        
        return self.df.head(n)
