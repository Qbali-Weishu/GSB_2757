#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
客服工单分析命令行工具
自动读取工单记录文件，根据关键词分类，统计分析趋势，检测预警
"""

import argparse
import sys
import os
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd

# 添加 src 目录到模块搜索路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.config import DEFAULT_ISSUE_TYPES, DEFAULT_OUTPUT_CONFIG
from src.data_loader import DataLoader
from src.classifier import TicketClassifier
from src.analyzer import TicketAnalyzer
from src.simulator import TicketSimulator
from src.validator import TicketValidator

# 尝试导入 rich 用于美化输出
try:
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    from rich import box
    RICH_AVAILABLE = True
    console = Console()
except ImportError:
    RICH_AVAILABLE = False

# 检查 openpyxl 依赖
try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False


def check_openpyxl_available() -> bool:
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


def print_header():
    """打印程序头部"""
    header = """
╔══════════════════════════════════════════════════════════════╗
║                     客服工单分析工具 v1.0                       ║
║         自动分类 · 统计分析 · 趋势追踪 · 预警检测               ║
╚══════════════════════════════════════════════════════════════╝
"""
    print(header)


def create_parser():
    """创建命令行参数解析器"""
    parser = argparse.ArgumentParser(
        description='客服工单分析命令行工具 - 自动分类、统计分析、趋势追踪、预警检测',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
使用示例:
  # 1. 生成模拟工单数据
  python ticket_analyzer.py simulate --count 1000 --output tickets.csv
  
  # 2. 分析工单数据（完整流程）
  python ticket_analyzer.py analyze --file tickets.csv --period week --alert-threshold 0.3
  
  # 3. 只进行分类
  python ticket_analyzer.py classify --file tickets.csv --output classified.csv
  
  # 4. 验证系统功能
  python ticket_analyzer.py validate
  
  # 5. 查看预设的问题类型和关键词
  python ticket_analyzer.py show-types
        '''
    )
    
    # 子命令解析器
    subparsers = parser.add_subparsers(dest='command', help='可用命令')
    
    # ========== analyze 命令 ==========
    analyze_parser = subparsers.add_parser('analyze', help='完整分析流程（加载-分类-统计-趋势-预警）')
    analyze_parser.add_argument('--file', '-f', required=True, help='工单数据文件路径（支持 .csv, .xlsx, .json）')
    analyze_parser.add_argument('--encoding', '-e', default='utf-8', help='文件编码格式（默认：utf-8）')
    analyze_parser.add_argument('--period', '-p', choices=['week', 'month'], default='week', help='趋势分析周期（默认：week）')
    analyze_parser.add_argument('--week-start', '-ws', 
        choices=['monday', 'mon', 'tuesday', 'tue', 'wednesday', 'wed', 
                 'thursday', 'thu', 'friday', 'fri', 'saturday', 'sat', 'sunday', 'sun'],
        default='monday', 
        help='周起始日（默认：monday，可选：monday/mon, tuesday/tue, ..., sunday/sun）')
    analyze_parser.add_argument('--alert-threshold', '-at', type=float, default=0.3, help='预警阈值（比例，默认：0.3 即 30%）')
    analyze_parser.add_argument('--min-count', '-mc', type=int, default=5, help='预警最小数量阈值（默认：5）')
    analyze_parser.add_argument('--date-column', '-dc', help='日期列名（可选，自动识别）')
    analyze_parser.add_argument('--desc-column', '-desc', help='问题描述列名（可选，自动识别）')
    analyze_parser.add_argument('--product-column', '-pc', help='产品列名（可选，自动识别）')
    analyze_parser.add_argument('--output', '-o', help='输出分析结果到文件（可选）')
    analyze_parser.add_argument('--top-n', '-n', type=int, default=10, help='显示前N个问题类型（默认：10）')
    
    # ========== classify 命令 ==========
    classify_parser = subparsers.add_parser('classify', help='仅对工单进行分类')
    classify_parser.add_argument('--file', '-f', required=True, help='工单数据文件路径')
    classify_parser.add_argument('--encoding', '-e', default='utf-8', help='文件编码格式')
    classify_parser.add_argument('--desc-column', '-desc', help='问题描述列名（可选，自动识别）')
    classify_parser.add_argument('--output', '-o', required=True, help='输出分类结果到文件')
    classify_parser.add_argument('--show-stats', '-s', action='store_true', help='显示分类统计信息')
    
    # ========== simulate 命令 ==========
    simulate_parser = subparsers.add_parser('simulate', help='生成模拟工单数据')
    simulate_parser.add_argument('--count', '-c', type=int, default=1000, help='生成工单数量（默认：1000）')
    simulate_parser.add_argument('--start-date', '-sd', help='开始日期（格式：YYYY-MM-DD，默认：2个月前）')
    simulate_parser.add_argument('--end-date', '-ed', help='结束日期（格式：YYYY-MM-DD，默认：今天）')
    simulate_parser.add_argument('--no-product', '-np', action='store_true', help='不包含产品信息')
    simulate_parser.add_argument('--no-trend', '-nt', action='store_true', help='不添加趋势变化（用于测试）')
    simulate_parser.add_argument('--output', '-o', required=True, help='输出文件路径（支持 .csv, .xlsx, .json）')
    
    # ========== validate 命令 ==========
    validate_parser = subparsers.add_parser('validate', help='验证系统功能完整性和逻辑准确性')
    validate_parser.add_argument('--verbose', '-v', action='store_true', help='显示详细验证信息')
    
    # ========== show-types 命令 ==========
    show_types_parser = subparsers.add_parser('show-types', help='显示预设的问题类型和关键词')
    show_types_parser.add_argument('--output', '-o', help='输出到 JSON 文件（可选）')
    
    return parser


def cmd_analyze(args):
    """执行完整分析流程"""
    print("\n正在执行完整分析流程...\n")
    
    # 1. 加载数据
    print("[1/5] 加载数据...")
    loader = DataLoader(args.file, args.encoding)
    df = loader.load()
    print(f"    成功加载 {len(df)} 条记录")
    
    # 2. 预处理数据
    print("\n[2/5] 预处理数据...")
    processed_df = loader.preprocess(
        date_column=args.date_column,
        desc_column=args.desc_column,
        product_column=args.product_column
    )
    
    # 获取识别的列名
    info = loader.get_basic_info()
    key_columns = info.get("识别的关键列", {})
    date_col = key_columns.get("日期列") or args.date_column
    desc_col = key_columns.get("问题描述列") or args.desc_column
    product_col = key_columns.get("产品列") or args.product_column
    
    print(f"    日期列: {date_col}")
    print(f"    问题描述列: {desc_col}")
    if product_col:
        print(f"    产品列: {product_col}")
    
    # 3. 自动分类
    print("\n[3/5] 自动分类...")
    classifier = TicketClassifier()
    classified_df = classifier.classify_dataframe(
        df=processed_df,
        desc_column=desc_col
    )
    
    # 获取分类统计
    stats = classifier.get_classification_stats(classified_df)
    print(f"    识别到 {stats.get('类型数量')} 种问题类型")
    
    # 4. 统计分析
    print("\n[4/5] 统计分析...")
    analyzer = TicketAnalyzer(
        trend_period=args.period,
        week_start=args.week_start,
        alert_threshold=args.alert_threshold,
        min_count_threshold=args.min_count
    )
    
    analysis_stats = analyzer.get_statistics(
        df=classified_df,
        type_column="问题类型",
        product_column=product_col
    )
    
    # 5. 趋势分析和预警
    print("\n[5/5] 趋势分析和预警检测...")
    trend = None
    alerts = []
    
    if date_col:
        trend = analyzer.get_trend_analysis(
            df=classified_df,
            date_column=date_col,
            type_column="问题类型",
            product_column=product_col
        )
        
        alerts = analyzer.get_alerts(
            df=classified_df,
            date_column=date_col,
            type_column="问题类型"
        )
    
    # 输出结果
    print_analysis_results(
        stats=analysis_stats,
        trend=trend,
        alerts=alerts,
        top_n=args.top_n
    )
    
    # 保存结果到文件
    if args.output:
        save_results(classified_df, analysis_stats, trend, alerts, args.output)
        print(f"\n分析结果已保存到: {args.output}")


def print_analysis_results(stats, trend, alerts, top_n=10):
    """打印分析结果"""
    if RICH_AVAILABLE:
        _print_rich_results(stats, trend, alerts, top_n)
    else:
        _print_simple_results(stats, trend, alerts, top_n)


def _print_rich_results(stats, trend, alerts, top_n=10):
    """使用 Rich 打印美化结果"""
    console.print("\n" + "="*80)
    console.print(Panel.fit("[bold green]分析结果汇总[/bold green]"))
    console.print("="*80)
    
    # 基本统计
    console.print("\n[bold blue]📊 基本统计:[/bold blue]")
    console.print(f"  总记录数: {stats.get('总记录数')}")
    console.print(f"  问题类型数量: {stats.get('问题类型数量')}")
    
    # 问题类型统计表格
    type_stats = stats.get('按问题类型统计', [])
    if type_stats:
        table = Table(title="问题类型统计", box=box.ROUNDED)
        table.add_column("排名", style="cyan", justify="center")
        table.add_column("问题类型", style="magenta")
        table.add_column("数量", style="green", justify="right")
        table.add_column("占比(%)", style="yellow", justify="right")
        
        for i, item in enumerate(type_stats[:top_n], 1):
            table.add_row(
                str(i),
                item["问题类型"],
                str(item["数量"]),
                f"{item['占比(%)']:.2f}"
            )
        
        console.print(table)
    
    # 产品统计（如果有）
    if '按产品统计' in stats:
        product_stats = stats.get('按产品统计', [])
        table = Table(title="产品统计", box=box.ROUNDED)
        table.add_column("排名", style="cyan", justify="center")
        table.add_column("产品", style="magenta")
        table.add_column("数量", style="green", justify="right")
        table.add_column("占比(%)", style="yellow", justify="right")
        
        for i, item in enumerate(product_stats[:top_n], 1):
            table.add_row(
                str(i),
                item["产品"],
                str(item["数量"]),
                f"{item['占比(%)']:.2f}"
            )
        
        console.print(table)
    
    # 趋势分析
    if trend:
        console.print(f"\n[bold blue]📈 趋势分析 ({trend.get('周期类型')}):[/bold blue]")
        periods = trend.get('周期列表', [])
        console.print(f"  周期数量: {len(periods)}")
        
        if periods:
            console.print(f"  周期范围: {periods[0]} 至 {periods[-1]}")
        
        # 趋势变化
        trend_changes = trend.get('趋势变化分析', {})
        if trend_changes:
            table = Table(title="问题类型趋势变化", box=box.ROUNDED)
            table.add_column("问题类型", style="magenta")
            table.add_column("上一周期", style="cyan", justify="right")
            table.add_column("当前周期", style="green", justify="right")
            table.add_column("变化数量", style="yellow", justify="right")
            table.add_column("变化比例(%)", style="bold", justify="right")
            
            for issue_type, change in trend_changes.items():
                change_num = change.get("变化数量", 0)
                change_ratio = change.get("变化比例", 0)
                
                # 根据变化方向设置颜色
                if change_num > 0:
                    change_style = "red"
                elif change_num < 0:
                    change_style = "green"
                else:
                    change_style = "white"
                
                # 处理变化比例显示
                if isinstance(change_ratio, str):
                    # 已经是字符串（如"暴增"）
                    ratio_display = change_ratio
                else:
                    # 数字类型，格式化显示
                    ratio_display = f"{change_ratio:+.2f}%"
                
                table.add_row(
                    issue_type,
                    str(change.get("上一周期数量", 0)),
                    str(change.get("当前周期数量", 0)),
                    f"[{change_style}]{change_num}[/{change_style}]",
                    f"[{change_style}]{ratio_display}[/{change_style}]"
                )
            
            console.print(table)
    
    # 预警信息
    console.print(f"\n[bold blue]⚠️ 预警信息:[/bold blue]")
    if alerts:
        console.print(f"  [bold red]检测到 {len(alerts)} 个预警![/bold red]")
        
        table = Table(title="预警详情", box=box.ROUNDED)
        table.add_column("预警级别", style="bold", justify="center")
        table.add_column("问题类型", style="magenta")
        table.add_column("上一周期", style="cyan", justify="right")
        table.add_column("当前周期", style="green", justify="right")
        table.add_column("变化比例(%)", style="red", justify="right")
        
        for alert in alerts:
            level = alert.get("预警级别", "低")
            level_style = {
                "高": "bold red",
                "中": "bold yellow",
                "低": "bold blue"
            }.get(level, "white")
            
            # 处理变化比例显示
            change_ratio = alert.get("变化比例(%)", 0)
            if isinstance(change_ratio, str):
                ratio_display = change_ratio
            else:
                ratio_display = f"{change_ratio:.2f}%"
            
            table.add_row(
                f"[{level_style}]{level}[/{level_style}]",
                alert.get("问题类型", ""),
                str(alert.get("上一周期数量", 0)),
                str(alert.get("当前周期数量", 0)),
                ratio_display
            )
        
        console.print(table)
    else:
        console.print("  [green]未检测到预警[/green]")


def _print_simple_results(stats, trend, alerts, top_n=10):
    """简单文本输出（无 Rich）"""
    print("\n" + "="*80)
    print("分析结果汇总")
    print("="*80)
    
    # 基本统计
    print("\n📊 基本统计:")
    print(f"  总记录数: {stats.get('总记录数')}")
    print(f"  问题类型数量: {stats.get('问题类型数量')}")
    
    # 问题类型统计
    type_stats = stats.get('按问题类型统计', [])
    if type_stats:
        print("\n问题类型统计:")
        print(f"{'排名':<6}{'问题类型':<20}{'数量':>10}{'占比(%)':>10}")
        print("-"*50)
        for i, item in enumerate(type_stats[:top_n], 1):
            print(f"{i:<6}{item['问题类型']:<20}{item['数量']:>10}{item['占比(%)']:>10.2f}")
    
    # 产品统计
    if '按产品统计' in stats:
        product_stats = stats.get('按产品统计', [])
        print("\n产品统计:")
        print(f"{'排名':<6}{'产品':<20}{'数量':>10}{'占比(%)':>10}")
        print("-"*50)
        for i, item in enumerate(product_stats[:top_n], 1):
            print(f"{i:<6}{item['产品']:<20}{item['数量']:>10}{item['占比(%)']:>10.2f}")
    
    # 趋势分析
    if trend:
        print(f"\n📈 趋势分析 ({trend.get('周期类型')}):")
        periods = trend.get('周期列表', [])
        print(f"  周期数量: {len(periods)}")
        if periods:
            print(f"  周期范围: {periods[0]} 至 {periods[-1]}")
        
        trend_changes = trend.get('趋势变化分析', {})
        if trend_changes:
            print("\n问题类型趋势变化:")
            print(f"{'问题类型':<20}{'上一周期':>10}{'当前周期':>10}{'变化':>10}{'变化比例(%)':>15}")
            print("-"*70)
            for issue_type, change in trend_changes.items():
                change_num = change.get("变化数量", 0)
                change_ratio = change.get("变化比例", 0)
                
                # 处理变化比例显示
                if isinstance(change_ratio, str):
                    ratio_display = change_ratio
                else:
                    ratio_display = f"{change_ratio:>+15.2f}%"
                
                print(f"{issue_type:<20}"
                      f"{change.get('上一周期数量', 0):>10}"
                      f"{change.get('当前周期数量', 0):>10}"
                      f"{change_num:>+10}"
                      f"{ratio_display:>15}")
    
    # 预警信息
    print("\n⚠️ 预警信息:")
    if alerts:
        print(f"  检测到 {len(alerts)} 个预警!")
        print("\n预警详情:")
        print(f"{'预警级别':<10}{'问题类型':<20}{'上一周期':>10}{'当前周期':>10}{'变化比例(%)':>15}")
        print("-"*70)
        for alert in alerts:
            change_ratio = alert.get("变化比例(%)", 0)
            if isinstance(change_ratio, str):
                ratio_display = change_ratio
            else:
                ratio_display = f"{change_ratio:>15.2f}%"
            
            print(f"{alert.get('预警级别', '低'):<10}"
                  f"{alert.get('问题类型', ''):<20}"
                  f"{alert.get('上一周期数量', 0):>10}"
                  f"{alert.get('当前周期数量', 0):>10}"
                  f"{ratio_display:>15}")
    else:
        print("  未检测到预警")


def cmd_classify(args):
    """执行分类命令"""
    print("\n正在执行工单分类...\n")
    
    # 加载数据
    print("[1/3] 加载数据...")
    loader = DataLoader(args.file, args.encoding)
    df = loader.load()
    print(f"    成功加载 {len(df)} 条记录")
    
    # 预处理
    print("\n[2/3] 预处理数据...")
    processed_df = loader.preprocess(desc_column=args.desc_column)
    key_columns = loader.get_basic_info().get("识别的关键列", {})
    desc_col = key_columns.get("问题描述列") or args.desc_column
    print(f"    问题描述列: {desc_col}")
    
    # 分类
    print("\n[3/3] 自动分类...")
    classifier = TicketClassifier()
    classified_df = classifier.classify_dataframe(
        df=processed_df,
        desc_column=desc_col
    )
    
    # 显示统计
    if args.show_stats:
        stats = classifier.get_classification_stats(classified_df)
        print(f"\n分类统计:")
        print(f"  总记录数: {stats.get('总记录数')}")
        print(f"  类型数量: {stats.get('类型数量')}")
        
        print("\n各类型分布:")
        for issue_type, count in stats.get('各类型数量', {}).items():
            percentage = stats.get('各类型占比(%)', {}).get(issue_type, 0)
            print(f"  {issue_type}: {count} 条 ({percentage:.2f}%)")
    
    # 保存结果
    classified_df.to_csv(args.output, index=False, encoding='utf-8-sig')
    print(f"\n分类结果已保存到: {args.output}")


def cmd_simulate(args):
    """执行模拟数据生成命令"""
    print("\n正在生成模拟工单数据...\n")
    
    simulator = TicketSimulator()
    
    print(f"  生成数量: {args.count} 条")
    if args.start_date:
        print(f"  开始日期: {args.start_date}")
    if args.end_date:
        print(f"  结束日期: {args.end_date}")
    print(f"  包含产品: {'否' if args.no_product else '是'}")
    print(f"  包含趋势: {'否' if args.no_trend else '是'}")
    print(f"  输出文件: {args.output}\n")
    
    simulator.generate_to_file(
        file_path=args.output,
        count=args.count,
        start_date=args.start_date,
        end_date=args.end_date,
        include_product=not args.no_product,
        add_trend=not args.no_trend
    )


def cmd_validate(args):
    """执行验证命令"""
    print("\n正在执行系统验证...\n")
    
    validator = TicketValidator()
    results = validator.validate_all()
    
    if args.verbose:
        validator.print_validation_report(results)
    else:
        # 简洁输出
        print("\n" + "="*60)
        print("验证结果摘要")
        print("="*60)
        
        for module_name, result in results.get("各模块验证结果", {}).items():
            status = result.get("状态", "未知")
            status_symbol = "✓" if status == "通过" else "✗"
            print(f"\n{status_symbol} {module_name}: {status}")
            
            errors = result.get("错误信息", [])
            if errors:
                for error in errors:
                    print(f"    - {error}")
        
        print(f"\n总体状态: {results.get('总体状态')}")


def cmd_show_types(args):
    """显示预设的问题类型和关键词"""
    print("\n预设问题类型和关键词:\n")
    
    if RICH_AVAILABLE:
        table = Table(title="问题类型配置", box=box.ROUNDED)
        table.add_column("问题类型", style="bold magenta")
        table.add_column("关键词", style="cyan")
        
        for issue_type, keywords in DEFAULT_ISSUE_TYPES.items():
            keywords_str = ", ".join(keywords[:5]) if keywords else "无"
            if len(keywords) > 5:
                keywords_str += f" ... (共 {len(keywords)} 个)"
            table.add_row(issue_type, keywords_str)
        
        console.print(table)
    else:
        for issue_type, keywords in DEFAULT_ISSUE_TYPES.items():
            print(f"\n【{issue_type}】")
            if keywords:
                print(f"  关键词: {', '.join(keywords)}")
            else:
                print(f"  关键词: 无（默认兜底类型）")
    
    # 输出到文件
    if args.output:
        import json
        with open(args.output, 'w', encoding='utf-8') as f:
            json.dump(DEFAULT_ISSUE_TYPES, f, ensure_ascii=False, indent=2)
        print(f"\n配置已保存到: {args.output}")


def save_results(classified_df, stats, trend, alerts, output_path):
    """保存分析结果到文件"""
    import json
    
    result = {
        "生成时间": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "基本统计": {
            "总记录数": stats.get('总记录数'),
            "问题类型数量": stats.get('问题类型数量')
        },
        "问题类型统计": stats.get('按问题类型统计', []),
        "产品统计": stats.get('按产品统计', []),
        "趋势分析": trend if trend else {},
        "预警信息": alerts
    }
    
    # 根据扩展名保存
    if output_path.endswith('.json'):
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2, default=str)
    elif output_path.endswith('.csv'):
        # 保存分类后的数据
        classified_df.to_csv(output_path, index=False, encoding='utf-8-sig')
    elif output_path.endswith('.xlsx'):
        # 保存到 Excel，包含多个 sheet
        if not check_openpyxl_available():
            print("\n无法保存 Excel 文件，操作已取消。")
            return
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # 分类数据
            classified_df.to_excel(writer, sheet_name='分类数据', index=False)
            
            # 统计信息
            stats_df = pd.DataFrame(stats.get('按问题类型统计', []))
            if not stats_df.empty:
                stats_df.to_excel(writer, sheet_name='类型统计', index=False)
            
            # 预警信息
            if alerts:
                alerts_df = pd.DataFrame(alerts)
                alerts_df.to_excel(writer, sheet_name='预警信息', index=False)


def main():
    """主函数"""
    print_header()
    
    parser = create_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    try:
        if args.command == 'analyze':
            cmd_analyze(args)
        elif args.command == 'classify':
            cmd_classify(args)
        elif args.command == 'simulate':
            cmd_simulate(args)
        elif args.command == 'validate':
            cmd_validate(args)
        elif args.command == 'show-types':
            cmd_show_types(args)
    except Exception as e:
        print(f"\n错误: {e}")
        if os.environ.get('DEBUG', '').lower() == 'true':
            import traceback
            traceback.print_exc()
        sys.exit(1)
    
    print("\n执行完成!")


if __name__ == '__main__':
    main()
