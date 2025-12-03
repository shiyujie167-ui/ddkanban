from flask import Flask, jsonify, render_template
import pymysql
import pandas as pd
from pymysql.cursors import DictCursor
from datetime import datetime, timedelta
app = Flask(__name__)

# ✅ 需要统计的技能组（去掉尾部空格/制表符后的一致名称）
ACTIVE_GROUPS = (
    '其他咨询',
    '催单咨询',
    '活动补贴咨询',
    '兜底咨询组',
    '跨服务商技能组 暂未使用 默认工作时间9点 不可更改'
)
GROUPS_SQL_LIST = ", ".join(f"'{g}'" for g in ACTIVE_GROUPS)
# 展示名称映射：后端统一 trim 后用原始名称聚合，前端展示短名
DISPLAY_GROUP_MAP = {
    '跨服务商技能组 暂未使用 默认工作时间9点 不可更改': '跨服务商'
}

# ✅ 数据库连接配置
db_config = {
    'host': '14.103.156.179',
    'port': 3306,
    'user': 'root',
    'password': 'ahs123456',
    'db': 'AHSLIST',
    'charset': 'utf8mb4',
    'cursorclass': DictCursor
}

# ✅ 所有图表 SQL 查询语句
sql_queries = {
    # 左上：大盘满意率
    "big_satisfaction_rate": f"""
        SELECT 
            ROUND(
                (SUM(verySatisfiedNum) + SUM(satisfiedNum)) * 100.0 / NULLIF(SUM(evaluationNum), 0),
                2
            ) AS satisfaction_rate
        FROM waitercontrast
        WHERE TRIM(REPLACE(groupName, '\\t', '')) IN ({GROUPS_SQL_LIST})
        AND DATE(STR_TO_DATE(sequence, '%Y-%m-%d %H:%i:%s')) = CURDATE();
    """,

    # 左上：员工总数（不管是否有接待）
    "total_employee_count": """
        SELECT COUNT(*) AS total FROM view_employeesatisfaction
        where responseAvgDuration != 0 and recevingNum != 0;
    """,

    # 左中：四环图 - 各组满意率
    "group_satisfaction_rates": """
        SELECT 
            region, employee_type_group,
            ROUND(SUM(satisfactNum) / NULLIF(SUM(evaluationNum), 0) * 100, 2) AS satisfaction_rate
        FROM view_employeesatisfaction
        GROUP BY region, employee_type_group;
    """,

    # 左下：滚动图 - 每个人正在接待量
    "receiving_by_waiter": """
        SELECT 
            name,
            recevingNum,
            ROUND(satisfactionRate, 2) AS satisfactionRate,
            responseAvgDuration
        FROM view_employeesatisfaction
        where responseAvgDuration != 0
        ORDER BY recevingNum DESC;
    """,

    # 中上：柱状图 - 今天 vs 昨天分时段接待量
    "half_hour_bar_chart": """
        SELECT 时间段, 接待数, 'today' AS source FROM jdtoday
        UNION ALL
        SELECT 时间段, 接待数, 'yesterday' AS source FROM jdyestoday;
    """,

    # 中上：折线图 - 今日预测分时段接待量
    "half_hour_prediction": """
        SELECT * FROM `咚咚预测拆分`
        WHERE 日期 = CURDATE();
    """,

    # 中下：倒序员工满意率
    "low_satisfaction_employees": """
        SELECT name, satisfactionRate
        FROM view_employeesatisfaction
        WHERE evaluationNum > 0
        ORDER BY satisfactionRate ASC
        LIMIT 10;
    """,

    # 右上常州组内负荷
    "load_changzhou_zn": """
        SELECT 
        ROUND(SUM(recevingNum) / COUNT(*), 2) AS 'load'
        FROM view_employeesatisfaction
        WHERE region = '常州' AND employee_type_group = '组内' AND recevingNum > 0;
    """,

    # 右上常州带教负荷
    "load_changzhou_dj": """
        SELECT 
        ROUND(SUM(recevingNum) / COUNT(*), 2) AS 'load'
        FROM view_employeesatisfaction
        WHERE region = '常州' AND employee_type_group = '带教' AND recevingNum > 0;
    """,

    # 右上威海组内负荷
    "load_weihai_zn": """
        SELECT 
        ROUND(SUM(recevingNum) / COUNT(*), 2) AS 'load'
        FROM view_employeesatisfaction
        WHERE region = '威海' AND employee_type_group = '组内' AND recevingNum > 0;
    """,

    # 右上威海带教负荷
    "load_weihai_dj": """
        SELECT 
        ROUND(SUM(recevingNum) / COUNT(*), 2) AS 'load'
        FROM view_employeesatisfaction
        WHERE region = '威海' AND employee_type_group = '带教' AND recevingNum > 0;
    """,

    # 右下：今天分时段满意率和响应时长
    "response_time_and_satisfaction": """
        SELECT 时间段, ROUND(满意率, 2) AS satisfaction_rate, 响应时长
        FROM jdtoday
        ORDER BY 时间段;
    """
}
def classify_load(load):
    if load is None:
        return "未知"
    elif load < 100:
        return "正常"
    elif load < 120:
        return "一级负荷"
    elif load < 140:
        return "二级负荷"
    elif load < 160:
        return "三级负荷"
    else:
        return "四级负荷"


def get_current_and_previous_loads():
    try:
        db = pymysql.connect(**db_config)
        cursor = db.cursor()

        selected_dept = "回收在线"
        selected_date = datetime.now().strftime("%Y-%m-%d")

        def get_half_hour_labels(now=None):
            now = now or datetime.now()
            rounded_minute = 0 if now.minute < 30 else 30
            current = now.replace(minute=rounded_minute, second=0, microsecond=0)
            previous = current - timedelta(minutes=30)
            return current.strftime("%H:%M"), previous.strftime("%H:%M")

        def generate_time_slots():
            start = datetime.strptime("07:30", "%H:%M")
            end = datetime.strptime("23:30", "%H:%M")
            slots = []
            while start <= end:
                label = start.strftime("%H:%M")
                slots.append((label, start, start + timedelta(minutes=30)))
                start += timedelta(minutes=30)
            return slots

        def slot_in_interval(start, end, interval_str):
            try:
                if not interval_str or "-" not in interval_str:
                    return False
                istart, iend = interval_str.split("-")
                istart = datetime.strptime(istart.strip(), "%H:%M")
                iend = datetime.strptime(iend.strip(), "%H:%M")
                if iend < istart:
                    iend += timedelta(days=1)
                return not (end <= istart or start >= iend)
            except:
                return False

        # 排班数据
        cursor.execute("""
            SELECT 
                e.name AS 姓名,
                e.account AS 账号,
                e.department AS 部门,
                e.employee_type AS 员工类型,
                e.efficiency AS 人效,
                s.shift AS 班次,
                s.lunch_time AS 午餐时间,
                s.dinner_time AS 晚餐时间,
                s.leave_interval AS 请假时间段,
                s.off_interval AS 放休时间段,
                s.overtime_interval AS 加班时间段,
                s.overtime_interval2 AS 加班2时间段
            FROM schedules s
            JOIN employees e ON s.employee_name = e.name
            WHERE s.date = %s AND e.department = %s
        """, (selected_date, selected_dept))
        schedule_df = pd.DataFrame(cursor.fetchall())

        # 支援信息
        cursor.execute("SELECT * FROM support_shifts WHERE date = %s", (selected_date,))
        support_df = pd.DataFrame(cursor.fetchall())

        # 人效映射
        cursor.execute("SELECT * FROM efficiency_mapping")
        eff_map = {(row["department"], row["employee_type"]): float(row["efficiency"]) for row in cursor.fetchall()}

        # 进线量
        cursor.execute(f"""
            SELECT 
                DATE_FORMAT(FROM_UNIXTIME(FLOOR(UNIX_TIMESTAMP(sequence) / 1800) * 1800), '%%H:%%i') AS 时段,
                SUM(receiveNum) AS 进线量
            FROM waitercontrast
            WHERE DATE(sequence) = %s
              AND TRIM(REPLACE(groupName, '\\t', '')) IN ({GROUPS_SQL_LIST})
            GROUP BY 时段
        """, (selected_date,))
        incoming_df = pd.DataFrame(cursor.fetchall())
        incoming_map = dict(zip(incoming_df["时段"], incoming_df["进线量"]))

        slots = generate_time_slots()
        support_adjust = {label: 0.0 for label, _, _ in slots}

        for _, row in support_df.iterrows():
            interval = row["support_interval"]
            emp_type = row["employee_type"]
            support_dept = row["support_dept"]
            source_dept = row.get("source_dept", selected_dept)
            if selected_dept not in [support_dept, source_dept]:
                continue
            eff_val = eff_map.get((support_dept if selected_dept == support_dept else source_dept, emp_type), 15)
            for label, start, end in slots:
                if slot_in_interval(start, end, interval):
                    support_adjust[label] += eff_val if selected_dept == support_dept else -eff_val

        eff_result = {}
        for label, start, end in slots:
            total_eff = 0.0
            for _, row in schedule_df.iterrows():
                try:
                    s, e = row["班次"].split("-")
                    s = datetime.strptime(s.strip(), "%H:%M")
                    e = datetime.strptime(e.strip(), "%H:%M") if e.strip() != "24:00" else datetime.strptime("00:00", "%H:%M") + timedelta(days=1)
                    if e <= start or s >= end:
                        continue
                    exclude = any([
                        slot_in_interval(start, end, row.get("午餐时间", "")),
                        slot_in_interval(start, end, row.get("晚餐时间", "")),
                        slot_in_interval(start, end, row.get("请假时间段", "")),
                        slot_in_interval(start, end, row.get("放休时间段", ""))
                    ])
                    include_overtime = any([
                        slot_in_interval(start, end, row.get("加班时间段", "")),
                        slot_in_interval(start, end, row.get("加班2时间段", ""))
                    ])
                    if (not exclude and s <= end and e >= start) or include_overtime:
                        total_eff += float(row.get("人效", 15))
                except:
                    continue
            total_eff += support_adjust[label]
            eff_result[label] = round(total_eff, 2)

        current_label, prev_label = get_half_hour_labels()      
        #current_load_raw = incoming_map.get(current_label, 0) / eff_result.get(current_label, 1) if eff_result.get(current_label, 0) else None
        now = datetime.now()
        slot_start_time = datetime.strptime(current_label, "%H:%M")
        slot_start_datetime = now.replace(hour=slot_start_time.hour, minute=slot_start_time.minute, second=0, microsecond=0)
        minutes_passed = max(1, int((now - slot_start_datetime).total_seconds() // 60))

        # 计算修正后的人效
        expected_eff = (eff_result.get(current_label, 0) / 30) * minutes_passed
        current_load_raw = incoming_map.get(current_label, 0) / expected_eff if expected_eff else None

        prev_load_raw = incoming_map.get(prev_label, 0) / eff_result.get(prev_label, 1) if eff_result.get(prev_label, 0) else None

        current_load = round(current_load_raw * 100, 1) if current_load_raw is not None else None
        prev_load = round(prev_load_raw * 100, 1) if prev_load_raw is not None else None


        return {
            "code": 200,
            "data": {
                "current_half_hour": current_label,
                "current_load": f"{current_load:.1f}%" if current_load is not None else None,
                "current_level": classify_load(current_load),
                "previous_half_hour": prev_label,
                "previous_load": f"{prev_load:.1f}%" if prev_load is not None else None,
                "previous_level": classify_load(prev_load)
            }
        }



    except Exception as e:
        return {"code": 500, "error": str(e)}

    finally:
        if 'db' in locals():
            db.close()


# ✅ 通用数据获取函数
def fetch_data(query_key):
    try:
        conn = pymysql.connect(**db_config)
        with conn.cursor() as cursor:
            cursor.execute(sql_queries[query_key])
            result = cursor.fetchall()
        return {"code": 200, "data": result}
    except Exception as e:
        return {"code": 500, "error": str(e)}
    finally:
        if 'conn' in locals():
            conn.close()


@app.route('/')
def index():
    return render_template('index.html')  # 渲染 HTML 并传递变量

# ✅ 各接口定义
# 左上：大盘满意率（所有人的满意数 / 总评价数）
@app.route("/api/satisfaction_rate")
def api_satisfaction_rate():
    return jsonify(fetch_data("big_satisfaction_rate"))

# 左上：总人数
@app.route("/api/employee_count")
def api_employee_count():
    return jsonify(fetch_data("total_employee_count"))


# 左中：四环图 - 分组满意率（常州组内、常州带教、威海组内、威海带教）
@app.route("/api/group_satisfaction_rates")
def api_group_satisfaction_rates():
    return jsonify(fetch_data("group_satisfaction_rates"))

# 左下：滚动图 - 每个员工当前正在接待的客户数量
@app.route("/api/receiving_by_waiter")
def api_receiving_by_waiter():
    return jsonify(fetch_data("receiving_by_waiter"))

# 中上：柱状图 - 每半小时的接待量（今天 vs 昨天）
@app.route("/api/half_hour_bar_chart")
def api_half_hour_bar_chart():
    return jsonify(fetch_data("half_hour_bar_chart"))

# 中上：折线图 - 今日预测分时段接待量
@app.route("/api/half_hour_prediction")
def api_half_hour_prediction():
    return jsonify(fetch_data("half_hour_prediction"))


# 中下：曲线图 - 员工满意率倒序，用于识别低满意率员工
@app.route("/api/low_satisfaction_employees")
def api_low_satisfaction_employees():
    return jsonify(fetch_data("low_satisfaction_employees"))

# 右上：饼图 - 常州组内
@app.route("/api/load_changzhou_zn")
def api_load_changzhou_zn():
    return jsonify(fetch_data("load_changzhou_zn"))

# 右上：饼图 - 常州带教
@app.route("/api/load_changzhou_dj")
def api_load_changzhou_dj():
    return jsonify(fetch_data("load_changzhou_dj"))

# 右上：饼图 - 威海组内
@app.route("/api/load_weihai_zn")
def api_load_weihai_zn():
    return jsonify(fetch_data("load_weihai_zn"))

# 右上：饼图 - 威海带教
@app.route("/api/load_weihai_dj")
def api_load_weihai_dj():
    return jsonify(fetch_data("load_weihai_dj"))

# 右下：折线图 - 今天每半小时的满意率与响应时长走势
@app.route("/api/response_time_and_satisfaction")
def api_response_time_and_satisfaction():
    return jsonify(fetch_data("response_time_and_satisfaction"))

@app.route("/api/current_loads")
def api_current_loads():
    return jsonify(get_current_and_previous_loads())

@app.route("/api/group_half_hour_today")
def api_group_half_hour_today():
    try:
        conn = pymysql.connect(**db_config)
        with conn.cursor() as cursor:
            # 本地时间的今天 00:00
            now = datetime.now()
            day_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

            # 当前半小时档：起点 & 终点（例如 18:00~18:30 或 18:30~19:00）
            rounded_min = 0 if now.minute < 30 else 30
            current_slot_start = now.replace(minute=rounded_min, second=0, microsecond=0)
            current_slot_end = current_slot_start + timedelta(minutes=30)

            groups = ACTIVE_GROUPS

            # 仅统计 day_start ~ current_slot_end 之间的数据；groupName 统一清洗 \t/空白
            placeholders = ", ".join(["%s"] * len(groups))
            sql = f"""
            SELECT
              grp AS groupName,
              CONCAT(
                LPAD(HOUR(seq_dt), 2, '0'), ':',
                CASE WHEN MINUTE(seq_dt) < 30 THEN '00' ELSE '30' END
              ) AS 时间段,
              SUM(receiveNum) AS 接待数
            FROM (
              SELECT
                TRIM(REPLACE(groupName, '\\t', '')) AS grp,
                receiveNum,
                COALESCE(
                  STR_TO_DATE(sequence, '%%Y-%%m-%%d %%H:%%i:%%s'),
                  STR_TO_DATE(sequence, '%%Y/%%m/%%d %%H:%%i:%%s'),
                  STR_TO_DATE(REPLACE(sequence,'T',' '), '%%Y-%%m-%%d %%H:%%i:%%s'),
                  CAST(sequence AS DATETIME)
                ) AS seq_dt
              FROM waitercontrast
              WHERE TRIM(REPLACE(groupName, '\\t', '')) IN ({placeholders})
                AND sequence IS NOT NULL
            ) t
            WHERE seq_dt >= %s AND seq_dt < %s
            GROUP BY grp, 时间段;
            """
            cursor.execute(sql, (*groups, day_start, current_slot_end))
            rows = cursor.fetchall()

        # 生成 07:30 ~ 当前档 的半小时标签（砍掉未来时间段）
        def generate_time_slots_until_current():
            start = datetime.strptime("07:30", "%H:%M")
            # 当前档标签（例如 "18:00" 或 "18:30"）
            cur_label = current_slot_start.strftime("%H:%M")
            slots = []
            while start.strftime("%H:%M") <= cur_label:
                slots.append(start.strftime("%H:%M"))
                start += timedelta(minutes=30)
            return slots

        time_slots = generate_time_slots_until_current()
        groups_list = [DISPLAY_GROUP_MAP.get(g, g) for g in groups]

        # 初始化为 0
        grid = {g: {ts: 0 for ts in time_slots} for g in groups_list}

        # 写入查询结果（只会落在 <= 当前档的时间段）
        for r in rows:
            g = DISPLAY_GROUP_MAP.get(r["groupName"], r["groupName"])
            ts = r["时间段"]
            cnt = int(r["接待数"] or 0)
            if g in grid and ts in grid[g]:
                grid[g][ts] = cnt

        # 扁平化输出（不包含未来时间段）
        data = []
        for g in groups_list:
            for ts in time_slots:
                data.append({
                    "groupName": g,
                    "时间段": ts,
                    "接待数": grid[g][ts],
                })

        return jsonify({"code": 200, "data": data})
    except Exception as e:
        return jsonify({"code": 500, "error": str(e)})
    finally:
        if 'conn' in locals():
            conn.close()


# ✅ 启动服务器
if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5431, debug=True)
