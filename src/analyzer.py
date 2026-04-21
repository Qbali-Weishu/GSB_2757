import pandas as pd
import numpy as np
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
import math

from src.config import DEFAULT_OUTPUT_CONFIG, WEEK_START_DAYS


class TicketAnalyzer:
    """工单数据分析器"""
    
    def __init__(self, 
                 trend_period: str = "week",
                 week_start: str = "monday",
                 alert_threshold: float = 0.3,
                 min_count_threshold: int = 5):
        """
        初始化分析器
        
        Args:
            trend_period: 趋势分析周期，可选 'week' 或 'month'
            week_start: 周起始日，可选 'monday', 'tuesday', ..., 'sunday'（或缩写 'mon', 'tue' 等）
            alert_threshold: 预警阈值（比例）
            min_count_threshold: 预警最小数量阈值
        """
        self.trend_period = trend_period
        self.alert_threshold = alert_threshold
        self.min_count_threshold = min_count_threshold
        
        # 设置周起始日
        self.week_start = week_start.lower()
        if self.week_start not in WEEK_START_DAYS:
            raise ValueError(
                f"无效的周起始日: {week_start}。"
                f"支持的选项: {', '.join(WEEK_START_DAYS.keys())}"
            )
        self.week_freq = WEEK_START_DAYS[self.week_start]
    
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
    
    def _format_week_period(self, grouper_obj) -> str:
        """
        格式化周周期为字符串
        
        Args:
            grouper_obj: pd.Grouper 分组对象 (Timestamp)
            
        Returns:
            格式化的周字符串，如 "2024-01-01 至 2024-01-07"
        """
        # grouper_obj 是每周的起始时间戳 (周一)
        start_date = grouper_obj
        end_date = start_date + timedelta(days=6)
        return f"{start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}"
    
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
        
        # 按周期分组 - 使用 pd.Grouper 避免跨年问题
        if self.trend_period == "week":
            # 使用 pd.Grouper 按周分组，支持配置周起始日，支持跨年
            df['周期'] = df.groupby(pd.Grouper(key=date_column, freq=self.week_freq)).ngroup()
            # 获取每周的起始日期
            week_starts = df.groupby(pd.Grouper(key=date_column, freq=self.week_freq))[date_column].min()
            # 创建周期到字符串的映射
            period_map = {}
            for i, (week_start, _) in enumerate(week_starts.items()):
                period_map[i] = self._format_week_period(week_start)
            # 映射周期编号到字符串
            df['周期'] = df['周期'].map(period_map)
            period_label = "周"
        else:  # month
            # 使用 pd.Grouper 按月分组（ME = Month End，新版本pandas使用ME替代M）
            df['周期'] = df.groupby(pd.Grouper(key=date_column, freq='ME')).ngroup()
            # 获取每月的起始日期
            month_starts = df.groupby(pd.Grouper(key=date_column, freq='ME'))[date_column].min()
            # 创建周期到字符串的映射
            period_map = {}
            for i, (month_start, _) in enumerate(month_starts.items()):
                period_map[i] = month_start.strftime('%Y-%m')
            # 映射周期编号到字符串
            df['周期'] = df['周期'].map(period_map)
            period_label = "月"
        
        # 按周期和问题类型统计
        trend_data = df.groupby(['周期', type_column]).size().reset_index(name='数量')
        
        # 创建透视表
        pivot_table = trend_data.pivot(
            index='周期', 
            columns=type_column, 
            values='数量'
        ).fillna(0).astype(int)
        
        # 获取所有周期（按时间顺序）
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
                
                # 处理无穷大的显示
                if math.isinf(change_ratio):
                    change_ratio_display = "暴增"
                    change_ratio_value = float('inf')
                else:
                    change_ratio_display = round(change_ratio * 100, 2)
                    change_ratio_value = change_ratio
                
                trend_changes[issue_type] = {
                    "周期": periods[-1],
                    "上一周期数量": previous_count,
                    "当前周期数量": current_count,
                    "变化数量": current_count - previous_count,
                    "变化比例": change_ratio_display,
                    "变化比例值": change_ratio_value
                }
        
        # 按产品趋势分析
        product_trend = {}
        if product_column and product_column in df.columns:
            product_trend_data = df.groupby(['周期', product_column]).size().reset_index(name='数量')
            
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
            # 使用变化比例值进行判断
            change_ratio = change_data.get("变化比例值", 0)
            change_ratio_display = change_data.get("变化比例", 0)
            
            # 检查是否达到预警条件
            # 对于暴增（从0到有），也需要检测
            is_alert = False
            
            if math.isinf(change_ratio):
                # 暴增情况：从0到有，且当前数量 >= 阈值
                if current_count >= self.min_count_threshold:
                    is_alert = True
            else:
                # 正常增长情况
                if (current_count >= self.min_count_threshold and 
                    change_ratio >= self.alert_threshold):
                    is_alert = True
            
            if is_alert:
                alerts.append({
                    "预警类型": "问题类型数量显著上升",
                    "问题类型": issue_type,
                    "周期": change_data.get("周期"),
                    "上一周期数量": change_data.get("上一周期数量"),
                    "当前周期数量": current_count,
                    "变化数量": change_data.get("变化数量"),
                    "变化比例(%)": change_ratio_display,
                    "预警级别": self._get_alert_level(change_ratio)
                })
        
        # 按变化比例降序排序（暴增排前面）
        def sort_key(alert):
            ratio = alert["变化比例(%)"]
            if ratio == "暴增":
                return float('inf')
            return ratio
        
        alerts.sort(key=sort_key, reverse=True)
        
        return alerts
    
    def _get_alert_level(self, change_ratio: float) -> str:
        """
        根据变化比例确定预警级别
        
        Args:
            change_ratio: 变化比例（小数）
            
        Returns:
            预警级别
        """
        if math.isinf(change_ratio) or change_ratio >= 1.0:  # 暴增或增长100%以上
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
        
        # 按周期分组 - 使用 pd.Grouper
        if self.trend_period == "week":
            # 使用 pd.Grouper 按周分组，支持配置周起始日
            df['周期'] = df.groupby(pd.Grouper(key=date_column, freq=self.week_freq)).ngroup()
            week_starts = df.groupby(pd.Grouper(key=date_column, freq=self.week_freq))[date_column].min()
            period_map = {}
            for i, (week_start, _) in enumerate(week_starts.items()):
                period_map[i] = self._format_week_period(week_start)
            df['周期'] = df['周期'].map(period_map)
            period_label = "周"
        else:
            # 使用 pd.Grouper 按月分组（ME = Month End，新版本pandas使用ME替代M）
            df['周期'] = df.groupby(pd.Grouper(key=date_column, freq='ME')).ngroup()
            month_starts = df.groupby(pd.Grouper(key=date_column, freq='ME'))[date_column].min()
            period_map = {}
            for i, (month_start, _) in enumerate(month_starts.items()):
                period_map[i] = month_start.strftime('%Y-%m')
            df['周期'] = df['周期'].map(period_map)
            period_label = "月"
        
        # 按产品、周期和问题类型统计
        product_type_data = df.groupby([product_column, '周期', type_column]).size().reset_index(name='数量')
        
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
