$(window).load(function () { $(".loading").fadeOut() })
$(function () {

    left_top();
    echarts_3();
    echarts_4();
    echarts_5();
    four_pie();
    other_div()

    // 调整刷新时间
    setInterval(() => {
        left_top();
        echarts_3();
        echarts_4();
        echarts_5();
        four_pie();
        other_div()
    }, 1 * 60 * 1000);


    function other_div() {
        fetch("/api/satisfaction_rate").then(res => res.json()).then(res => {
            document.getElementById("satisfaction_rate").innerText = res.data[0].satisfaction_rate
        })

        fetch("/api/employee_count").then(res => res.json()).then(res => {
            document.getElementById("employee_count").innerText = res.data[0].total
        })

        fetch("/api/receiving_by_waiter").then(res => res.json()).then(res => {
            const header = document.getElementById("table_header");
            header.innerHTML = "";  // ✅ 清空表头
            ["姓名", "接待数", "满意率", "均响"].forEach(v => {
                const span = document.createElement("span");
                span.innerText = v;
                header.appendChild(span);
            });

            const body = document.getElementById("table_content");
            body.innerHTML = "";  // ✅ 清空内容
            res.data.forEach(v => {
                const li = document.createElement("li");
                const p = document.createElement("p");
                ["name", "recevingNum", "satisfactionRate", "responseAvgDuration"].forEach(key => {
                    const span = document.createElement("span");
                    span.innerText = v[key];
                    p.appendChild(span);
                });
                li.appendChild(p);
                body.appendChild(li);
            });
        });
    }


    async function left_top() {
        const res = await fetch("/api/current_loads").then(res => res.json());
        console.log(res)
        left_top_div(
            "echart1",
            res.data.previous_load,
            res.data.previous_level,
            res.data.previous_half_hour
        )
        left_top_div(
            "echart2",
            res.data.current_load,
            res.data.current_level,
            res.data.current_half_hour
        )

    }
    async function four_pie() {
        const allData = await fetch("/api/group_satisfaction_rates").then(res => res.json());
        console.log(allData)
        const value_format_fn = value => value ? value.satisfaction_rate : 0;
        const myArr = ["常州组内", "常州带教", "威海组内", "威海带教"].map(v => {
            return {
                name: v,
                value: value_format_fn(allData.data.find(i => i.region + i.employee_type_group == v))
            }
        })

        zb1(myArr[0].name, myArr[0].value);
        zb2(myArr[1].name, myArr[1].value);
        zb3(myArr[2].name, myArr[2].value);
        zb4(myArr[3].name, myArr[3].value);
    }
    async function left_top_div(target, value, type, time) {
        function addHalfHour(timeStr) {
            const [hours, minutes] = timeStr.split(':').map(Number);
            const date = new Date();
            date.setHours(hours);
            date.setMinutes(minutes);
            date.setSeconds(0);
            date.setMilliseconds(0);

            // 加上30分钟（1800000毫秒）
            date.setTime(date.getTime() + 30 * 60 * 1000);

            const newHours = String(date.getHours()).padStart(2, '0');
            const newMinutes = String(date.getMinutes()).padStart(2, '0');

            return `${newHours}:${newMinutes}`;
        }

        const div = document.getElementById(target)
        const color = ['white', '#73c0de', '#5470c6', '#91cc75', '#fac858', '#ee6666'][["未知", "正常", "一级负荷", "二级负荷", "三级负荷", "四级负荷"].findIndex(v => v == type)]
        div.innerHTML = `
              <div style="width:100%;height: 100%;display: flex;flex-direction: column;justify-content: space-around;align-items: center;">
                <div style="color: ${color};font-size: 70px;font-weight: bolder;">${value}</div>
                <div style="color: ${color};font-size: 28px;">${type}</div>
                <div style="color: white;">时间段：${time} - ${addHalfHour(time)}</div>
              </div>`
    }
    async function echarts_3() {
        const res = await fetch("/api/group_half_hour_today").then(res => res.json());
        console.log(res,'aaa');
        const seriseArr = Array.from(new Set(res.data.map(v=>v.groupName)));
        const xAxisArr = Array.from(new Set(res.data.map(v=>v.时间段)));


        /*   */
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('echart3'),'dark');

        option = {
            color: ['#62c98d', '#4ecdc4', '#1a9bfc', '#ffe66d', '#ff7f50', '#9b59b6'],
            backgroundColor:"transparent",
            legend:{},
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    lineStyle: {
                        color: '#dddc6b'
                    }
                }
            },
            grid: {
                left: '0%',
                top: '40px',
                right: '0%',
                bottom: '2%',
                containLabel: true
            },

            xAxis: [{
                type: 'category',
                boundaryGap: false,
                axisTick: {
                    show: false,
                },
                axisLabel: {
                    // interval: 0,
                    // rotate:50,
                    show: true,
                    splitNumber: 15,
                    textStyle: {
                        color: "rgba(255,255,255,.6)",
                        fontSize: '16',
                    },
                },
                axisLine: {
                    lineStyle: {
                        color: 'rgba(255,255,255,.1)'
                    }

                },

                data: xAxisArr

            }],

            yAxis: [{
                type: 'value',
                axisTick: { show: false },
                axisLine: {
                    lineStyle: {
                        color: 'rgba(255,255,255,.1)'
                    }
                },
                axisLabel: {
                    textStyle: {
                        color: "rgba(255,255,255,.6)",
                        fontSize: 16,
                    },
                },

                splitLine: {
                    lineStyle: {
                        color: 'rgba(255,255,255,.1)'
                    }
                }
            }],
            series: seriseArr.map(v=>{
                return {
                    name:v,
                    type:"line",
                    symbolSize:1,
                    // 是否平滑折线
                    smooth:false,
                    data:xAxisArr.map(value=>res.data.find(item=>item.groupName==v&&item.时间段==value)?.接待数)
                }
            })

        };

        // 使用刚指定的配置项和数据显示图表。
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
    async function echarts_4() {
        const res = await fetch("/api/half_hour_bar_chart").then(res => res.json());
        const half_hour_prediction = await fetch("/api/half_hour_prediction").then(res => res.json());
        console.log(res, half_hour_prediction)
        const xAxisData = Array.from(new Set(res.data.map(v => v["时间段"])));
        const fn = (source) => {
            return xAxisData.map(v => {
                const item = res.data.find(value => value.source == source && value["时间段"] == v);
                return item ? item["接待数"] : 0
            })
        }
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('echart4'));
        option = {
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'shadow'
                }
            },
            legend: {
                align: 'right',
                right: '40%',
                top: '0%',
                textStyle: {
                    color: "#fff",
                    fontSize: '16',

                },
                itemWidth: 32,
                itemHeight: 16,
                itemGap: 35
            },
            grid: {
                left: '0%',
                top: '40px',
                right: '0%',
                bottom: '2%',
                containLabel: true
            },
            xAxis: [{
                type: 'category',
                data: xAxisData,
                axisLine: {
                    show: true,
                    lineStyle: {
                        color: "rgba(255,255,255,.1)",
                        width: 1,
                        type: "solid"
                    },
                },

                axisTick: {
                    show: false,
                },
                axisLabel: {
                    // interval: 0,
                    // rotate:50,
                    show: true,
                    splitNumber: 15,
                    textStyle: {
                        color: "rgba(255,255,255,.6)",
                        fontSize: '16',
                    },
                },
            }],
            yAxis: [{
                type: 'value',
                axisLabel: {
                    //formatter: '{value} %'
                    show: true,
                    textStyle: {
                        color: "rgba(255,255,255,.6)",
                        fontSize: '16',
                    },
                },
                axisTick: {
                    show: false,
                },
                axisLine: {
                    show: true,
                    lineStyle: {
                        color: "rgba(255,255,255,.1	)",
                        width: 1,
                        type: "solid"
                    },
                },
                splitLine: {
                    lineStyle: {
                        color: "rgba(255,255,255,.1)",
                    }
                }
            }],
            series: [{
                name: '昨天',
                type: 'bar',
                data: fn("yesterday"),
                itemStyle: {
                    normal: {
                        color: '#2f89cf',
                        opacity: 1,
                        barBorderRadius: 5,
                    }
                }
            }, {
                name: '今天',
                type: 'bar',
                data: fn("today"),
                itemStyle: {
                    normal: {
                        color: '#62c98d',
                        opacity: 1,
                        barBorderRadius: 5,
                    }
                }
            },
            {
                name: "预测",
                type: "line",
                data: xAxisData.map(v => half_hour_prediction.data[0][v]),
                itemStyle: {
                    normal: {
                        color: "#fac858"
                    }
                }
            }
            ]
        };

        /*   */
        // 使用刚指定的配置项和数据显示图表。
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
    async function echarts_5() {
        const res = await fetch("/api/response_time_and_satisfaction").then(res => res.json());
        console.log(res)
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('echart5'));
        option = {
            //  backgroundColor: '#00265f',
            tooltip: {
                trigger: 'axis',
                axisPointer: {
                    type: 'shadow'
                }
            },
            legend: {
                align: 'right',
                right: '40%',
                top: '0%',
                textStyle: {
                    color: "#fff",
                    fontSize: '16',

                },

                itemGap: 35
            },
            grid: {
                left: '0%',
                top: '40px',
                right: '0%',
                bottom: '2%',
                containLabel: true
            },
            xAxis: [{
                type: 'category',
                data: res.data.map(v => v.时间段),
                axisLine: {
                    show: true,
                    lineStyle: {
                        color: "rgba(255,255,255,.1)",
                        width: 1,
                        type: "solid"
                    },
                },
                axisTick: {
                    show: false,
                },
                axisLabel: {
                    // interval: 0,
                    // rotate:50,
                    show: true,
                    splitNumber: 15,
                    textStyle: {
                        color: "rgba(255,255,255,.6)",
                        fontSize: '16',
                    },
                },
            }],
            yAxis: [
                {
                    max: 100,
                    type: 'value',
                    axisLabel: {
                        //formatter: '{value} %'
                        show: true,
                        textStyle: {
                            color: "rgba(255,255,255,.6)",
                            fontSize: '16',
                        },
                    },
                    axisTick: {
                        show: false,
                    },
                    axisLine: {
                        show: true,
                        lineStyle: {
                            color: "rgba(255,255,255,.1	)",
                            width: 1,
                            type: "solid"
                        },
                    },
                    splitLine: {
                        lineStyle: {
                            color: "rgba(255,255,255,.1)",
                        }
                    }
                },
                {
                    max: 50,
                    type: 'value',
                    axisLabel: {
                        //formatter: '{value} %'
                        show: true,
                        textStyle: {
                            color: "rgba(255,255,255,.6)",
                            fontSize: '16',
                        },
                    },
                    axisTick: {
                        show: false,
                    },
                    axisLine: {
                        show: true,
                        lineStyle: {
                            color: "rgba(255,255,255,.1	)",
                            width: 1,
                            type: "solid"
                        },
                    },
                    splitLine: {
                        lineStyle: {
                            color: "rgba(255,255,255,.1)",
                        }
                    }
                }
            ],
            series: [{
                name: "满意率",
                type: 'line',
                data: res.data.map(v => v.satisfaction_rate),

                itemStyle: {
                    normal: {
                        color: '#2f89cf',
                        opacity: 1,

                        barBorderRadius: 5,
                    }
                }
            }, {
                name: '响应时长',
                type: 'line',
                yAxisIndex: 1,
                data: res.data.map(v => v.响应时长),
                barWidth: '15',
                // barGap: 1,
                itemStyle: {
                    normal: {
                        color: '#62c98d',
                        opacity: 1,
                        barBorderRadius: 5,
                    }
                }
            },
            ]
        };


        // 使用刚指定的配置项和数据显示图表。
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }

    function zb1(name, value) {
        var v1 = value//结算数
        var v2 = 100 - value//未结算数
        var v3 = 100//总订单数
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('zb1'));
        option = {
            series: [{
                type: 'pie',
                radius: ['60%', '70%'],
                color: '#49bcf7',
                label: {
                    normal: {
                        position: 'center'
                    }
                },
                data: [{
                    value: v1,
                    name,
                    label: {
                        normal: {
                            formatter: (v1 / v3 * 100).toFixed(1) + '%',
                            textStyle: {
                                fontSize: 24,
                                color: '#fff',
                            }
                        }
                    }
                },
                {
                    value: v2,
                    label: {
                        normal: {
                            formatter: function (params) {
                                return name
                            },
                            textStyle: {
                                color: '#aaa',
                                fontSize: 16
                            }
                        }
                    },
                    itemStyle: {
                        normal: {
                            color: 'rgba(255,255,255,.2)'
                        },
                        emphasis: {
                            color: '#fff'
                        }
                    },
                }]
            }]
        };
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
    function zb2(name, value) {
        var v1 = value//结算数
        var v2 = 100 - value//未结算数
        var v3 = 100//总订单数
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('zb2'));
        option = {

            //animation: false,
            series: [{
                type: 'pie',
                radius: ['60%', '70%'],
                color: '#49bcf7',
                label: {
                    normal: {
                        position: 'center'
                    }
                },
                data: [{
                    value: v1,
                    name,
                    label: {
                        normal: {
                            formatter: (v1 / v3 * 100).toFixed(1) + '%',
                            textStyle: {
                                fontSize: 24,
                                color: '#fff',
                            }
                        }
                    }
                }, {
                    value: v2,
                    label: {
                        normal: {
                            formatter: function (params) {
                                return name
                            },
                            textStyle: {
                                color: '#aaa',
                                fontSize: 16
                            }
                        }
                    },
                    itemStyle: {
                        normal: {
                            color: 'rgba(255,255,255,.2)'
                        },
                        emphasis: {
                            color: '#fff'
                        }
                    },
                }]
            }]
        };
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
    function zb3(name, value) {
        var v1 = value//结算数
        var v2 = 100 - value//未结算数
        var v3 = 100//总订单数
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('zb3'));
        option = {
            series: [{

                type: 'pie',
                radius: ['60%', '70%'],
                color: '#62c98d',
                label: {
                    normal: {
                        position: 'center'
                    }
                },
                data: [{
                    value: v1,
                    name,
                    label: {
                        normal: {
                            formatter: (v1 / v3 * 100).toFixed(1) + '%',
                            textStyle: {
                                fontSize: 24,
                                color: '#fff',
                            }
                        }
                    }
                }, {
                    value: v2,
                    label: {
                        normal: {
                            formatter: function (params) {
                                return name
                            },
                            textStyle: {
                                color: '#aaa',
                                fontSize: 16
                            }
                        }
                    },
                    itemStyle: {
                        normal: {
                            color: 'rgba(255,255,255,.2)'
                        },
                        emphasis: {
                            color: '#fff'
                        }
                    },
                }]
            }]
        };
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
    function zb4(name, value) {
        var v1 = value//结算数
        var v2 = 100 - value//未结算数
        var v3 = 100//总订单数
        // 基于准备好的dom，初始化echarts实例
        var myChart = echarts.init(document.getElementById('zb4'));
        option = {
            series: [{

                type: 'pie',
                radius: ['60%', '70%'],
                color: '#29d08a',
                label: {
                    normal: {
                        position: 'center'
                    }
                },
                data: [{
                    value: v1,
                    name,
                    label: {
                        normal: {
                            formatter: (v1 / v3 * 100).toFixed(1) + '%',
                            textStyle: {
                                fontSize: 24,
                                color: '#fff',
                            }
                        }
                    }
                }, {
                    value: v2,
                    label: {
                        normal: {
                            formatter: function (params) {
                                return name
                            },
                            textStyle: {
                                color: '#aaa',
                                fontSize: 16
                            }
                        }
                    },
                    itemStyle: {
                        normal: {
                            color: 'rgba(255,255,255,.2)'
                        },
                        emphasis: {
                            color: '#fff'
                        }
                    },
                }]
            }]
        };
        myChart.setOption(option);
        window.addEventListener("resize", function () {
            myChart.resize();
        });
    }
})

















