from app.charts_panel import ChartsPanel


def test_set_summary_and_none(qapp, make_summary):
    panel = ChartsPanel()
    for summary in (make_summary(), None, make_summary(differing=(2,)), None):
        panel.set_summary(summary)
        for card in panel.cards:
            card.canvas.draw()
    assert all(card.pages.currentWidget() is card.empty_label for card in panel.cards)


def test_empty_state_before_results(qapp):
    panel = ChartsPanel()
    assert all(card.pages.currentWidget() is card.empty_label for card in panel.cards)
    assert not panel.length_card.toggle_button.isEnabled()


def test_charts_show_after_results(qapp, make_summary):
    panel = ChartsPanel()
    panel.set_summary(make_summary())
    assert panel.time_card.pages.currentWidget() is panel.time_card.canvas
    assert panel.visited_card.pages.currentWidget() is panel.visited_card.canvas
    assert panel.length_card.pages.currentWidget() is panel.length_card.summary_page


def test_median_mean_switch_changes_title_and_bars(qapp, make_summary):
    panel = ChartsPanel()
    panel.set_summary(make_summary())
    card = panel.time_card
    assert card.title_label.text() == "Median Execution Time"
    assert [p.get_height() for p in card.axes.patches] == [12.6, 6.1]

    panel.statistic_combo.setCurrentIndex(1)
    assert card.title_label.text() == "Mean Execution Time"
    assert [p.get_height() for p in card.axes.patches] == [14.0, 7.0]


def test_length_card_toggle_switches_pages(qapp, make_summary):
    panel = ChartsPanel()
    panel.set_summary(make_summary(pairs=50))
    card = panel.length_card
    assert "all 50 pairs" in card.summary_text.toPlainText()
    assert card.summary_title.text() == "Consistent Results"
    assert card.toggle_button.text() == "Show chart"

    card.toggle_button.click()
    assert card.pages.currentWidget() is card.canvas and card.toggle_button.text() == "Show summary"
    panel.set_summary(panel._summary)  # the same results keep the page
    assert card.pages.currentWidget() is card.canvas
    card.toggle_button.click()
    assert card.pages.currentWidget() is card.summary_page


def test_inconsistent_summary_is_reported(qapp, make_summary):
    panel = ChartsPanel()
    panel.set_summary(make_summary(pairs=5, differing=(4,)))
    assert panel.length_card.summary_title.text() == "Inconsistent Results"
    assert panel.length_card.summary_text.toPlainText() == "Route lengths differ for 1 of 5 pairs: #4"
