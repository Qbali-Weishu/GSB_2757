import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta

from src.config import DEFAULT_OUTPUT_CONFIG


class TicketAnalyzer:
    """工单数据分析器"""
    
    def __init__(self, 
                 trend_period: str = "week",
                 alert_threshold: float = 0.3,
                 min_count_threshold: int = 5):
        """
        初始化分析器
        
        Args:
            trend_period: 趋势分析周期，可选 'week' 或 'month'
            alert_threshold: 预警阈值（比例）
            min_count_threshold: 预警最小数量阈值
        """
        self.trend_period = trend_period
        self.alert_threshold = alert_threshold
        self.min_count_threshold = min_count_threshold
    
    def get_statistics(self, 
                       df: pd.DataFrame,
                       type_column: str = "问题类型",
                       product_column: Optional[str] = None) -> Dict[str, Any]:
        """
        获取统计信息
        
        Args:
            df: 已分类的工单数据 DataFrame
            type_column: 问题类型列名
            product_column: 产品列名（可选）
            
        Returns:
            包含统计信息的字典
        """
        if df is None or type_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的类型列: {type_column}")
        
        total_count = len(df)
        
        # 按问题类型统计
        type_counts = df[type_column].value_counts()
        type_stats = []
        for issue_type, count in type_counts.items():
            percentage = (count / total_count * 100) if total_count > 0 else 0
            type_stats.append({
                "问题类型": issue_type,
                "数量": count,
                "占比(%)": round(percentage, 2)
            })
        
        # 按产品统计（如果有产品列）
        product_stats = []
        if product_column and product_column in df.columns:
            product_counts = df[product_column].value_counts()
            for product, count in product_counts.items():
                percentage = (count / total_count * 100) if total_count > 0 else 0
                product_stats.append({
                    "产品": product,
                    "数量": count,
                    "占比(%)": round(percentage, 2)
                })
            
            # 按产品和问题类型交叉统计
            cross_stats = df.groupby([product_column, type_column]).size().reset_index(name='数量')
            cross_stats = cross_stats.sort_values(['产品', '数量'], ascending=[True, False])
        
        result = {
            "总记录数": total_count,
            "问题类型数量": len(type_counts),
            "按问题类型统计": type_stats,
        }
        
        if product_stats:
            result["按产品统计"] = product_stats
            result["产品-类型交叉统计"] = cross_stats.to_dict('records')
        
        return result
    
    def get_trend_analysis(self,
                           df: pd.DataFrame,
                           date_column: str,
                           type_column: str = "问题类型",
                           product_column: Optional[str] = None) -> Dict[str, Any]:
        """
        趋势分析
        
        Args:
            df: 工单数据 DataFrame
            date_column: 日期列名
            type_column: 问题类型列名
            product_column: 产品列名（可选）
            
        Returns:
            包含趋势分析结果的字典
        """
        if df is None or date_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的日期列: {date_column}")
        
        # 确保日期列是 datetime 类型
        df = df.copy()
        df[date_column] = pd.to_datetime(df[date_column], errors='coerce')
        df = df.dropna(subset=[date_column])
        
        if len(df) == 0:
            return {"错误": "没有有效的日期数据"}
        
        # 按周期分组
        if self.trend_period == "week":
            # 按周分组（周一为一周的开始）
            df['周期'] = df[date_column].dt.to_period('W-MON')
            period_label = "周"
        else:  # month
            df['周期'] = df[date_column].dt.to_period('M')
            period_label = "月"
        
        # 按周期和问题类型统计
        trend_data = df.groupby(['周期', type_column]).size().reset_index(name='数量')
        
        # 转换周期为字符串格式
        if self.trend_period == "week":
            trend_data['周期'] = trend_data['周期'].apply(
                lambda x: f"{x.start_time.strftime('%Y-%m-%d')} 至 {x.end_time.strftime('%Y-%m-%d')}"
            )
        else:
            trend_data['周期'] = trend_data['周期'].apply(
                lambda x: x.strftime('%Y-%m')
            )
        
        # 创建透视表
        pivot_table = trend_data.pivot(
            index='周期', 
            columns=type_column, 
            values='数量'
        ).fillna(0).astype(int)
        
        # 获取所有周期
        periods = pivot_table.index.tolist()
        
        # 计算各类型的趋势变化
        trend_changes = {}
        for issue_type in pivot_table.columns:
            counts = pivot_table[issue_type].tolist()
            if len(counts) >= 2:
                # 计算环比变化
                previous_count = counts[-2]
                current_count = counts[-1]
                
                if previous_count > 0:
                    change_ratio = (current_count - previous_count) / previous_count
                else:
                    change_ratio = float('inf') if current_count > 0 else 0
                
                trend_changes[issue_type] = {
                    "周期": periods[-1],
                    "上一周期数量": previous_count,
                    "当前周期数量": current_count,
                    "变化数量": current_count - previous_count,
                    "变化比例": round(change_ratio * 100, 2)
                }
        
        # 按产品趋势分析
        product_trend = {}
        if product_column and product_column in df.columns:
            product_trend_data = df.groupby(['周期', product_column]).size().reset_index(name='数量')
            
            if self.trend_period == "week":
                product_trend_data['周期'] = product_trend_data['周期'].apply(
                    lambda x: f"{x.start_time.strftime('%Y-%m-%d')} 至 {x.end_time.strftime('%Y-%m-%d')}"
                )
            else:
                product_trend_data['周期'] = product_trend_data['周期'].apply(
                    lambda x: x.strftime('%Y-%m')
                )
            
            product_pivot = product_trend_data.pivot(
                index='周期', 
                columns=product_column, 
                values='数量'
            ).fillna(0).astype(int)
            
            product_trend = {
                "周期列表": periods,
                "产品趋势数据": product_pivot.to_dict('index')
            }
        
        return {
            "周期类型": period_label,
            "周期列表": periods,
            "问题类型趋势数据": pivot_table.to_dict('index'),
            "趋势变化分析": trend_changes,
            "产品趋势分析": product_trend if product_trend else None
        }
    
    def get_alerts(self,
                  df: pd.DataFrame,
                  date_column: str,
                  type_column: str = "问题类型") -> List[Dict[str, Any]]:
        """
        检测预警（数量显著上升的问题类型）
        
        Args:
            df: 工单数据 DataFrame
            date_column: 日期列名
            type_column: 问题类型列名
            
        Returns:
            预警列表
        """
        if df is None or date_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的日期列: {date_column}")
        
        # 获取趋势分析数据
        trend_analysis = self.get_trend_analysis(
            df=df,
            date_column=date_column,
            type_column=type_column
        )
        
        if "错误" in trend_analysis:
            return []
        
        trend_changes = trend_analysis.get("趋势变化分析", {})
        
        alerts = []
        for issue_type, change_data in trend_changes.items():
            current_count = change_data.get("当前周期数量", 0)
            change_ratio = change_data.get("变化比例", 0) / 100  # 转换为小数
            
            # 检查是否达到预警条件
            if (current_count >= self.min_count_threshold and 
                change_ratio >= self.alert_threshold):
                
                alerts.append({
                    "预警类型": "问题类型数量显著上升",
                    "问题类型": issue_type,
                    "周期": change_data.get("周期"),
                    "上一周期数量": change_data.get("上一周期数量"),
                    "当前周期数量": current_count,
                    "变化数量": change_data.get("变化数量"),
                    "变化比例(%)": change_data.get("变化比例"),
                    "预警级别": self._get_alert_level(change_ratio)
                })
        
        # 按变化比例降序排序
        alerts.sort(key=lambda x: x["变化比例(%)"], reverse=True)
        
        return alerts
    
    def _get_alert_level(self, change_ratio: float) -> str:
        """
        根据变化比例确定预警级别
        
        Args:
            change_ratio: 变化比例（小数）
            
        Returns:
            预警级别
        """
        if change_ratio >= 1.0:  # 增长100%以上
            return "高"
        elif change_ratio >= 0.5:  # 增长50%以上
            return "中"
        else:  # 增长30%以上
            return "低"
    
    def get_product_complaint_trend(self,
                                    df: pd.DataFrame,
                                    date_column: str,
                                    product_column: str,
                                    type_column: str = "问题类型") -> Dict[str, Any]:
        """
        各产品投诉趋势分析
        
        Args:
            df: 工单数据 DataFrame
            date_column: 日期列名
            product_column: 产品列名
            type_column: 问题类型列名
            
        Returns:
            各产品投诉趋势分析结果
        """
        if df is None or product_column not in df.columns:
            raise ValueError(f"DataFrame 为空或不包含指定的产品列: {product_column}")
        
        # 确保日期列是 datetime 类型
        df = df.copy()
        df[date_column] = pd.to_datetime(df[date_column], errors='coerce')
        df = df.dropna(subset=[date_column])
        
        if len(df) == 0:
            return {"错误": "没有有效的日期数据"}
        
        # 按周期分组
        if self.trend_period == "week":
            df['周期'] = df[date_column].dt.to_period('W-MON')
            period_label = "周"
        else:
            df['周期'] = df[date_column].dt.to_period('M')
            period_label = "月"
        
        # 按产品、周期和问题类型统计
        product_type_data = df.groupby([product_column, '周期', type_column]).size().reset_index(name='数量')
        
        # 转换周期为字符串格式
        if self.trend_period == "week":
            product_type_data['周期'] = product_type_data['周期'].apply(
                lambda x: f"{x.start_time.strftime('%Y-%m-%d')} 至 {x.end_time.strftime('%Y-%m-%d')}"
            )
        else:
            product_type_data['周期'] = product_type_data['周期'].apply(
                lambda x: x.strftime('%Y-%m')
            )
        
        # 获取所有产品
        products = df[product_column].unique().tolist()
        
        # 按产品整理数据
        product_analysis = {}
        for product in products:
            product_data = product_type_data[product_type_data[product_column] == product]
            
            # 创建透视表
            if not product_data.empty:
                pivot = product_data.pivot(
                    index='周期', 
                    columns=type_column, 
                    values='数量'
                ).fillna(0).astype(int)
                
                product_analysis[product] = {
                    "周期列表": pivot.index.tolist(),
                    "趋势数据": pivot.to_dict('index')
                }
        
        return {
            "周期类型": period_label,
            "产品列表": products,
            "各产品投诉趋势": product_analysis
        }
