"""Check the two industry selectors and paired profit measures."""
from playwright.sync_api import expect


def check_pair(page, url):
    path = url + 'compare/'
    initial = path + '?left=722511&right=722512&area=00'
    swapped = path + '?left=722512&right=722511&area=00'
    page.goto(initial)
    expect(page.locator('.pair-chart strong')).to_have_text(['$2.41', '$2.72', '57.2%', '58.2%'])
    expect(page.locator('.pair-gap')).to_contain_text('lower')
    page.locator('#duo-swap').click()
    expect(page).to_have_url(swapped)
    expect(page.locator('#left-name')).to_contain_text('722512')
    expect(page.locator('.pair-chart strong')).to_have_text(['$2.72', '$2.41', '58.2%', '57.2%'])
    expect(page.locator('.pair-gap')).to_contain_text('higher')
    search = page.locator('#right-search')
    search.fill('photo')
    search.press('ArrowDown')
    expect(page.locator('#right-matches button').first).to_be_focused()
    page.keyboard.press('Escape')
    expect(search).to_be_focused()
    expect(search).to_have_value('')
    search.fill('photo')
    page.locator('#duo-copy').click()
    expect(page.locator('#duo-status')).not_to_be_empty()
    assert page.locator('#duo-link').evaluate('link => link.href') == swapped
    page.go_back()
    expect(page).to_have_url(initial)
    expect(page.locator('#left-name')).to_contain_text('722511')
    expect(search).to_have_value('')
    expect(page.locator('#both-region option[value="62"]')).to_contain_text('Neither published')
    page.locator('#both-region').select_option('62')
    expect(page.locator('.pair-chart strong')).to_have_text(['Unavailable'] * 4)
    expect(page.locator('.duo-track i')).to_have_count(0)
    page.goto(path + '?left=3364&right=722511&area=00')
    expect(page.locator('.pair-chart strong').first).to_have_text('-$2.38 (E)')
    expect(page.locator('.duo-track i.negative')).to_have_count(1)
    expect(page.locator('.pair-gap')).to_contain_text('grade E')
