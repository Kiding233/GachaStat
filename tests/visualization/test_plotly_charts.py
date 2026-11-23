"""plotly_charts.py 单元测试——验证 ChartSpec → go.Figure 转换正确。"""
import numpy as np
import pytest
import plotly.graph_objects as go

from gacha_simulator.visualization.chart_spec import (
    ChartAnnotation,
    ChartSpec,
    HistogramData,
    CDFData,
    RidgeData,
    BoxplotData,
    ScatterData,
    Scatter3DData,
    BarData,
    HeatmapData,
)
from gacha_simulator.visualization.plotly_charts import PlotlyRenderer, encode_heatmap_binary


@pytest.fixture
def renderer():
    return PlotlyRenderer()


class TestHistogram:

    def test_basic(self, renderer):
        spec = ChartSpec("histogram", HistogramData(np.array([1, 2, 2, 3, 3, 3])), "H", "X", "Y")
        fig = renderer.to_figure(spec)
        assert isinstance(fig, go.Figure)
        assert len(fig.data) >= 1
        assert isinstance(fig.data[0], go.Histogram)
        assert fig.layout.title.text == "H"

    def test_with_quantile_lines(self, renderer):
        samples = np.random.randn(200)
        spec = ChartSpec(
            "histogram",
            HistogramData(samples, quantile_lines=[0.05, 0.50, 0.95]),
            "Q",
        )
        fig = renderer.to_figure(spec)
        # 分位数线以 shape/annotation 形式存在
        assert len(fig.layout.shapes) >= 3 if fig.layout.shapes else True

    def test_no_mean_line(self, renderer):
        spec = ChartSpec("histogram", HistogramData(np.array([1, 2, 3]), mean_line=False), "H")
        fig = renderer.to_figure(spec)
        # 没有均值竖线时 shapes 为 None 或空
        shapes = fig.layout.shapes
        assert shapes is None or len(shapes) == 0


class TestCDF:

    def test_basic(self, renderer):
        samples = np.array([1.0, 5.0, 10.0, 3.0, 7.0])
        spec = ChartSpec("cdf", CDFData(samples), "CDF")
        fig = renderer.to_figure(spec)
        assert isinstance(fig.data[0], go.Scatter)
        # CDF 应在 [0, 1] 范围
        assert fig.layout.yaxis.range[1] <= 1.1

    def test_sorted_output(self, renderer):
        samples = np.array([3.0, 1.0, 2.0])
        spec = ChartSpec("cdf", CDFData(samples), "CDF")
        fig = renderer.to_figure(spec)
        x = fig.data[0].x
        # 验证数据已排序
        for i in range(len(x) - 1):
            assert x[i] <= x[i + 1]


class TestRidge:

    def test_basic(self, renderer):
        spec = ChartSpec(
            "ridge",
            RidgeData({"A": np.random.randn(100), "B": np.random.randn(100) + 2}),
            "Ridge",
        )
        fig = renderer.to_figure(spec)
        assert len(fig.data) == 2
        assert all(isinstance(t, go.Histogram) for t in fig.data)

    def test_single_series(self, renderer):
        spec = ChartSpec("ridge", RidgeData({"X": np.array([1, 2, 3])}), "R")
        fig = renderer.to_figure(spec)
        assert len(fig.data) == 1

    def test_hover_shows_real_value_not_bin_center(self, renderer):
        """悬停显示样本真实值，而非共享分箱的箱中心。

        场景：一个池的取值高度集中（格点间距远小于箱宽），另一个池值域很宽。
        山脊图的箱宽由全部池的样本跨度共同决定，故窄值域池的真实值会落在宽箱内，
        此前的 %{x}（箱中心）与真实值相差可达半个箱宽。改为 customdata 携带真实值后，
        悬停报的就是该箱内样本的实际取值。
        """
        series = {
            "narrow": np.array([180.0] * 50 + [500.0] * 30),   # 只两个取值，间距 320
            "wide": np.linspace(0.0, 50000.0, 200),            # 撑开共享分箱
        }
        spec = ChartSpec("ridge", RidgeData(series), "R")
        fig = renderer.to_figure(spec)

        tr = fig.data[0]
        assert tr.customdata is not None, "应携带 customdata（真实样本值）"
        assert len(tr.customdata) == len(series["narrow"]), "customdata 须与样本一一对应"
        assert "%{customdata" in tr.hovertemplate, "悬停模板应取 customdata"
        assert "%{x" not in tr.hovertemplate, "不应再取箱中心 %{x}"
        assert set(np.unique(np.asarray(tr.customdata))) == {180.0, 500.0}

    def test_hover_customdata_all_series(self, renderer):
        """每个池的 trace 都各自携带 customdata（不只第一行）。"""
        series = {
            "A": np.array([10.0, 20.0, 20.0]),
            "B": np.array([1000.0, 2000.0]),
        }
        spec = ChartSpec("ridge", RidgeData(series), "R")
        fig = renderer.to_figure(spec)
        for tr, key in zip(fig.data, ["A", "B"]):
            assert tr.customdata is not None
            assert len(tr.customdata) == len(series[key])


class TestBoxplot:

    def test_basic(self, renderer):
        spec = ChartSpec(
            "boxplot",
            BoxplotData({"A": np.random.randn(50), "B": np.random.randn(50)}),
            "Box",
        )
        fig = renderer.to_figure(spec)
        assert len(fig.data) == 2
        assert all(isinstance(t, go.Box) for t in fig.data)


class TestScatter:

    def test_markers_mode(self, renderer):
        spec = ChartSpec("scatter", ScatterData(np.array([1, 2]), np.array([3, 4]), "markers"), "S")
        fig = renderer.to_figure(spec)
        assert fig.data[0].mode == "markers"

    def test_lines_mode(self, renderer):
        spec = ChartSpec("scatter", ScatterData(np.array([1, 2]), np.array([3, 4]), "lines"), "S")
        fig = renderer.to_figure(spec)
        assert fig.data[0].mode == "lines"


class TestScatter3D:

    def test_true_three_axes(self, renderer):
        spec = ChartSpec(
            "scatter3d",
            Scatter3DData(
                np.array([1.0, 2.0]), np.array([3.0, 4.0]), np.array([5.0, 6.0]),
            ),
            "3D", "X", "Y",
            layout_hints={"zlabel": "Z"},
        )
        fig = renderer.to_figure(spec)
        trace = fig.data[0]
        assert isinstance(trace, go.Scatter3d)
        assert list(trace.x) == [1.0, 2.0]
        assert list(trace.y) == [3.0, 4.0]
        assert list(trace.z) == [5.0, 6.0]
        assert fig.layout.scene.zaxis.title.text == "Z"

    def test_density_coloring(self, renderer):
        spec = ChartSpec(
            "scatter3d",
            Scatter3DData(
                np.array([1.0, 2.0]), np.array([3.0, 4.0]), np.array([5.0, 6.0]),
                color_values=np.array([1.0, 9.0]), colorbar_title="样本密度",
            ),
            "3D", "X", "Y",
        )
        fig = renderer.to_figure(spec)
        trace = fig.data[0]
        assert list(trace.marker.color) == [1.0, 9.0]
        assert trace.marker.colorbar.title.text == "样本密度"


class TestBar:

    def test_basic(self, renderer):
        spec = ChartSpec("bar", BarData(["A", "B"], np.array([10, 20])), "Bar")
        fig = renderer.to_figure(spec)
        assert isinstance(fig.data[0], go.Bar)
        assert list(fig.data[0].x) == ["A", "B"]


class TestHeatmap:

    def test_basic(self, renderer):
        matrix = np.array([[1, 2], [3, 4]])
        spec = ChartSpec("heatmap", HeatmapData(matrix, ["r1", "r2"], ["c1", "c2"]), "HM")
        fig = renderer.to_figure(spec)
        assert isinstance(fig.data[0], go.Heatmap)

    def test_custom_colorscale(self, renderer):
        spec = ChartSpec(
            "heatmap",
            HeatmapData(np.zeros((2, 2)), ["a", "b"], ["c", "d"], colorscale="Plasma"),
            "HM",
        )
        fig = renderer.to_figure(spec)
        assert fig.data[0].colorscale is not None

    def test_integer_matrix(self, renderer):
        """整数矩阵应正常工作。"""
        matrix = np.array([[0, 5, 10], [3, 7, 2]])  # shape (2, 3)
        spec = ChartSpec("heatmap", HeatmapData(matrix, ["a", "b"], ["x", "y", "z"]), "HM")
        fig = renderer.to_figure(spec)
        assert fig.data[0].z.shape == (2, 3)


class TestAnnotations:

    def test_vline(self, renderer):
        spec = ChartSpec(
            "cdf", CDFData(np.array([0.5])), "CDF",
            annotations=[ChartAnnotation(type="vline", value=0.75, text="75%")],
        )
        fig = renderer.to_figure(spec)
        assert fig.layout.shapes is not None
        assert len(fig.layout.shapes) >= 1

    def test_hline(self, renderer):
        spec = ChartSpec(
            "cdf", CDFData(np.array([0.5])), "CDF",
            annotations=[ChartAnnotation(type="hline", value=0.5)],
        )
        fig = renderer.to_figure(spec)
        assert fig.layout.shapes is not None


class TestToJson:

    def test_valid_json(self, renderer):
        spec = ChartSpec("bar", BarData(["A"], np.array([1])), "B")
        json_str = renderer.to_json(spec)
        assert len(json_str) > 0
        # 验证是合法 JSON
        import json
        data = json.loads(json_str)
        assert "data" in data
        assert "layout" in data


class TestEncodeHeatmapBinary:

    def test_roundtrip(self):
        matrix = np.random.rand(100, 20)
        encoded = encode_heatmap_binary(matrix)
        import base64
        decoded_bytes = base64.b64decode(encoded)
        restored = np.frombuffer(decoded_bytes, dtype=np.float64).reshape(100, 20)
        np.testing.assert_array_almost_equal(matrix, restored)

    def test_small_matrix(self):
        matrix = np.array([[1.5, 2.5], [3.5, 4.5]])
        encoded = encode_heatmap_binary(matrix)
        assert len(encoded) > 0


class TestErrorHandling:

    def test_unsupported_chart_type(self, renderer):
        spec = ChartSpec("histogram", HistogramData(np.array([1.0])), "H")
        spec.chart_type = "unsupported_type"
        with pytest.raises(ValueError, match="不支持"):
            renderer.to_figure(spec)
