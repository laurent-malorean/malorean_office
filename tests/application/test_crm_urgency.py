"""L'urgence des actions d'un CRM au jour de l'horloge : jours de retard, à faire aujourd'hui, et leurs totaux."""

from tests.fakes import FixedClock
from wiki.application.crm_urgency import ActionUrgency, Urgency
from wiki.domain.crm import Action


def action(status, day):
    return Action(title="t", direction="IN", status=status, date=day)


def test_the_urgency_of_an_action_is_read_at_the_day_of_the_clock():
    urgency = ActionUrgency(FixedClock("2026-10-27"))

    assert urgency.today == "2026-10-27"
    assert urgency.of(action("TODO", "2026-10-20")) == Urgency(late_days=7, due_today=False)
    assert urgency.of(action("Progress", "2026-10-27")) == Urgency(late_days=0, due_today=True)
    assert urgency.of(action("TODO", "2026-10-28")) == Urgency(late_days=0, due_today=False)
    assert urgency.of(action("Done", "2026-10-01")) == Urgency(late_days=0, due_today=False)


def test_the_totals_count_late_and_due_today_actions():
    urgency = ActionUrgency(FixedClock("2026-10-27"))
    actions = [action("TODO", "2026-10-20"), action("WaitingFor", "2026-10-26"), action("TODO", "2026-10-27"),
               action("Done", "2026-10-01"), action("TODO", "2026-10-30")]

    assert urgency.counts(actions) == (2, 1)
