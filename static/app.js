(function () {
    'use strict';

    // Colors match the CSS variables in style.css
    const CHANNELS = [
        { id: 'temperature', key: 'temperature_c', label: 'Temperatura (°C)', color: '#ff6b6b', axis: 'yTemp', decimals: 1 },
        { id: 'humidity',    key: 'humidity_pct',  label: 'Humidade (%)',     color: '#4dabf7', axis: 'yHum',  decimals: 1 },
        { id: 'lux',         key: 'lux',           label: 'Lux',              color: '#ffd43b', axis: 'yLux',  decimals: 0 },
    ];

    // ~1 sample per second
    const WINDOWS = { '30s': 30, '5m': 300, 'all': Infinity };

    const TICK_COLOR = '#9aa3c0';
    const GRID_COLOR = 'rgba(154, 163, 192, 0.15)';

    let maxPoints = WINDOWS['30s'];
    let paused = false;

    const pauseBtn = document.getElementById('pauseBtn');
    const windowSelect = document.getElementById('windowSelect');

    function yAxis(channel, position, drawGrid) {
        return {
            type: 'linear',
            position: position,
            title: { display: true, text: channel.label, color: channel.color },
            ticks: { color: channel.color },
            grid: { color: GRID_COLOR, drawOnChartArea: drawGrid },
        };
    }

    const chart = new Chart(document.getElementById('liveChart'), {
        type: 'line',
        data: {
            datasets: CHANNELS.map(function (ch) {
                return {
                    label: ch.label,
                    data: [],
                    borderColor: ch.color,
                    backgroundColor: ch.color,
                    yAxisID: ch.axis,
                    borderWidth: 2,
                    pointRadius: 0,
                    tension: 0.2,
                };
            }),
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            animation: false,
            parsing: false,
            interaction: { mode: 'index', intersect: false },
            plugins: {
                legend: { labels: { color: TICK_COLOR } },
            },
            scales: {
                x: {
                    type: 'linear',
                    title: { display: true, text: 'Tempo (s)', color: TICK_COLOR },
                    ticks: { color: TICK_COLOR, maxTicksLimit: 10 },
                    grid: { color: GRID_COLOR },
                },
                yTemp: yAxis(CHANNELS[0], 'left', true),
                yHum:  yAxis(CHANNELS[1], 'right', false),
                yLux:  yAxis(CHANNELS[2], 'right', false),
            },
        },
    });

    function trim() {
        chart.data.datasets.forEach(function (ds) {
            if (ds.data.length > maxPoints) {
                ds.data.splice(0, ds.data.length - maxPoints);
            }
        });
    }

    function format(value, decimals) {
        return value.toFixed(decimals);
    }

    // Stats are computed over the points currently in the (sliding) window.
    function updateStats() {
        CHANNELS.forEach(function (ch, i) {
            const data = chart.data.datasets[i].data;
            const set = function (suffix, text) {
                document.getElementById(ch.id + '-' + suffix).textContent = text;
            };
            if (data.length === 0) {
                ['current', 'min', 'max', 'avg'].forEach(function (s) { set(s, '—'); });
                return;
            }
            let min = Infinity, max = -Infinity, sum = 0;
            for (let k = 0; k < data.length; k++) {
                const y = data[k].y;
                if (y < min) min = y;
                if (y > max) max = y;
                sum += y;
            }
            set('current', format(data[data.length - 1].y, ch.decimals));
            set('min', format(min, ch.decimals));
            set('max', format(max, ch.decimals));
            set('avg', format(sum / data.length, ch.decimals));
        });
    }

    // --- SSE stream ---
    const es = new EventSource('/stream');
    es.onmessage = function (event) {
        if (paused) return; // keep receiving, but don't plot

        let msg;
        try {
            msg = JSON.parse(event.data);
        } catch (err) {
            return;
        }

        const x = msg.timestamp_ms / 1000;
        CHANNELS.forEach(function (ch, i) {
            chart.data.datasets[i].data.push({ x: x, y: msg[ch.key] });
        });

        trim();
        updateStats();
        chart.update('none');
    };

    // --- Controls ---
    pauseBtn.addEventListener('click', function () {
        paused = !paused;
        pauseBtn.textContent = paused ? 'Retomar' : 'Pausar';
    });

    document.querySelectorAll('#controls input[type="checkbox"][data-channel]').forEach(function (cb) {
        cb.addEventListener('change', function () {
            const idx = CHANNELS.findIndex(function (ch) { return ch.id === cb.dataset.channel; });
            if (idx < 0) return;
            chart.setDatasetVisibility(idx, cb.checked);
            chart.options.scales[CHANNELS[idx].axis].display = cb.checked;
            chart.update('none');
        });
    });

    windowSelect.addEventListener('change', function () {
        maxPoints = WINDOWS[windowSelect.value];
        trim();
        updateStats();
        chart.update('none');
    });
})();
