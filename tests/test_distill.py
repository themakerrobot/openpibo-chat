"""distill.kd_loss: 같은 로짓이면 KL 0, 대답 자리(-100 아님)만 보고, alpha 1이면 CE만."""
import pytest

torch = pytest.importorskip("torch")
from distill import kd_loss  # noqa: E402


def test_kd_loss():
    torch.manual_seed(0)
    s = torch.randn(1, 5, 7)
    labels = torch.tensor([[-100, -100, 3, 1, 2]])
    loss, ce, kl = kd_loss(s, s.clone(), labels, alpha=0.5)
    assert kl.abs() < 1e-6 and torch.isclose(loss, 0.5 * ce)
    t = torch.randn(1, 5, 7)
    _, _, kl2 = kd_loss(s, t, labels, alpha=0.5)
    assert kl2 > 0
    t[:, :1] += 100                          # 손실이 없는 자리는 결과에 영향 없음
    _, _, kl3 = kd_loss(s, t, labels, alpha=0.5)
    assert torch.isclose(kl2, kl3)
    loss1, ce1, _ = kd_loss(s, t, labels, alpha=1.0)
    assert torch.isclose(loss1, ce1)
