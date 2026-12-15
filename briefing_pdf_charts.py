"""Rysowanie wykresów briefingu w PDF (ReportLab, bez przeglądarki), wg specyfikacji z briefing_charts."""
from reportlab.graphics.charts.barcharts import HorizontalBarChart, VerticalBarChart
from reportlab.graphics.charts.linecharts import HorizontalLineChart
from reportlab.graphics.shapes import Drawing, Line, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors

from briefing_charts import fmt_num

AXIS = colors.HexColor('#7f8c9b')
GRID = colors.HexColor('#dde3ea')
TEXT = colors.HexColor('#16202C')


def _nice_max(value):
    """Górna granica osi i krok: 'ładne' liczby (1, 2, 5 razy potęga 10)."""
    if value <= 0:
        return 1, 1
    import math
    exp = 10 ** math.floor(math.log10(value))
    for mult in (1, 2, 2.5, 5, 10):
        if value <= mult * exp:
            top = mult * exp
            break
    return top, top / (5 if mult in (1, 2.5, 5) else 4 if mult == 2 else 5)


def _label_format(unit):
    def fmt(v):
        if v is None:
            return ''
        if unit == '%':
            return fmt_num(v, 1) + ' %'
        return fmt_num(v, 0 if float(v).is_integer() else 1)
    return fmt


def _thin(labels, max_labels=14):
    step = max(1, -(-len(labels) // max_labels))
    return [lab if i % step == 0 else '' for i, lab in enumerate(labels)]


def _style_axes(chart, unit, font, top, step):
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = top
    chart.valueAxis.valueStep = step
    chart.valueAxis.labels.fontName = font
    chart.valueAxis.labels.fontSize = 7
    chart.valueAxis.labels.fillColor = TEXT
    chart.valueAxis.labelTextFormat = _label_format(unit)
    chart.valueAxis.visibleGrid = 1
    chart.valueAxis.gridStrokeColor = GRID
    chart.valueAxis.gridStrokeWidth = 0.5
    chart.valueAxis.strokeColor = AXIS
    chart.categoryAxis.strokeColor = AXIS
    chart.categoryAxis.labels.fontName = font
    chart.categoryAxis.labels.fontSize = 7
    chart.categoryAxis.labels.fillColor = TEXT


def chart_drawing(chart, width, font='DVSans'):
    """Drawing ReportLab dla jednego wykresu (kolejność i kolory jak na ekranie)."""
    kind, unit = chart['kind'], chart.get('unit') or ''
    values = [v for s in chart['series'] for v in s['values'] if v is not None]
    top, step = _nice_max(max(values) if values else 1)
    if unit == '%':
        top = max(top, 1)
    elif values and all(float(v).is_integer() for v in values) and top <= 5:
        top, step = max(top, 1), 1          # liczby całkowite: oś co 1, bez 0,5
    n = len(chart['labels'])
    color = colors.HexColor(chart['series'][0]['color'])

    if kind == 'hbar':
        height = 26 + 17 * n
        d = Drawing(width, height)
        c = HorizontalBarChart()
        left = 150
        c.x, c.y, c.width, c.height = left, 14, width - left - 36, height - 22
        c.data = [chart['series'][0]['values']]
        c.categoryAxis.categoryNames = chart['labels']
        c.categoryAxis.reverseDirection = 1
        c.categoryAxis.labels.boxAnchor = 'e'
        c.categoryAxis.labels.dx = -4
        c.categoryAxis.visibleTicks = 0
        c.bars[0].fillColor = color
        c.bars.strokeWidth = 0
        c.barWidth = 9
        c.groupSpacing = 7
        c.barLabelFormat = _label_format(unit)
        c.barLabels.fontName = font
        c.barLabels.fontSize = 7
        c.barLabels.fillColor = TEXT
        c.barLabels.nudge = 16
        _style_axes(c, unit, font, top, step)
        d.add(c)
        return d

    height = 150
    d = Drawing(width, height)
    if kind == 'line':
        c = HorizontalLineChart()
        c.x, c.y, c.width, c.height = 34, 34, width - 50, height - 48
        c.data = [chart['series'][0]['values']]
        c.joinedLines = 1
        c.lines[0].strokeColor = color
        c.lines[0].strokeWidth = 1.8
        c.lines[0].symbol = makeMarker('FilledCircle', size=4, fillColor=color, strokeColor=color)
        c.categoryAxis.categoryNames = _thin(chart['labels'])
        c.categoryAxis.labels.angle = 40
        c.categoryAxis.labels.boxAnchor = 'ne'
        c.categoryAxis.labels.dy = -3
        c.categoryAxis.visibleTicks = 0
        _style_axes(c, unit, font, top, step)
        d.add(c)
        return d

    c = VerticalBarChart()
    c.x, c.y, c.width, c.height = 34, 34, width - 50, height - 48
    c.data = [chart['series'][0]['values']]
    c.bars[0].fillColor = color
    c.bars.strokeWidth = 0
    c.groupSpacing = 3
    c.categoryAxis.categoryNames = _thin(chart['labels'])
    c.categoryAxis.labels.angle = 40
    c.categoryAxis.labels.boxAnchor = 'ne'
    c.categoryAxis.labels.dy = -3
    c.categoryAxis.visibleTicks = 0
    if n <= 20:
        c.barLabelFormat = _label_format(unit)
        c.barLabels.fontName = font
        c.barLabels.fontSize = 7
        c.barLabels.fillColor = TEXT
        c.barLabels.nudge = 7
    _style_axes(c, unit, font, top, step)
    d.add(c)
    return d
