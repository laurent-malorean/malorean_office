import threading

from wiki.infrastructure.background import ThreadBackground


def test_tasks_run_one_at_a_time_and_a_failure_does_not_stop_the_next():
    background = ThreadBackground()
    done = threading.Event()
    order = []

    def boom():
        order.append("boom")
        raise RuntimeError("échec")

    background.run(boom)
    background.run(lambda: (order.append("suite"), done.set()))

    assert done.wait(5)
    assert order == ["boom", "suite"]
