from io import StringIO
from datetime import date
from requests import get, post
import pandas as pd

# Simplified from https://github.com/anthonywu/clippercard/
# Login process: get CSRF token from login page -> POST to /dashboard with CSRF and credentials

# Gets BayPass card number from dashboard HTML
def get_baypass_card(html):
    index = html.find('pass-ip')
    if index == -1:
        return None
    # Search for card with BayPass badge
    card = html[index + 8:html.index('"', index)]
    index = html.index('<h6', index)
    index = html.index('>', index) + 1
    pass_name = html[index:html.index('<', index)].strip()
    if pass_name == 'BayPass':
        return card
    return get_baypass_card(html[index:])

# Login
def auth(csrf_token, cookies, email, password):
    auth_req = post('https://www.clippercard.com/dashboard', data={
        '_csrf': csrf_token,
        'authFailCount': '0',
        'postLoginUrl': '',
        'username': email,
        'password': password
    }, cookies=cookies)

    if auth_req.status_code == 200:
        return auth_req
    return None

def download_csv(csrf_token, cookies, start, end, card):
    period = start + ' - ' + end
    req = post('https://www.clippercard.com/download-trip-history/CSV',
        data=f'{{ "filterPeriod": "{period}", "filterTA": "{card}" }}',
        headers={
            'X-CSRF-TOKEN': csrf_token,
            'Content-Type': 'application/json;charset=UTF-8'
        }, cookies=cookies
    )
    if req.status_code != 200:
        raise RuntimeError('Failed to get history: ' + str(req.status_code) + ' ' + req.reason)
    return pd.read_csv(StringIO(req.text), usecols=['START LOCATION', 'END LOCATION', 'START DATE/TIME', 'END DATE/TIME', 'OPERATOR', 'TRIP ID']).astype(str)

months = {
    '01': 'January',
    '02': 'February',
    '03': 'March',
    '04': 'April',
    '05': 'May',
    '06': 'June',
    '07': 'July',
    '08': 'August',
    '09': 'September',
    '10': 'October',
    '11': 'November',
    '12': 'December',
}

def logout(cookies):
        post('https://www.clippercard.com/logout', data={ '${_csrf.parameterName}': '${_csrf.token}' }, cookies=cookies)

def get_history(email, password):
    # Get CSRF token and session cookies
    login_get = get('https://www.clippercard.com/web-login')
    if login_get.status_code != 200:
        logout(login_get.cookies)
        return (502, 'Could not access Clipper login.')
    index = login_get.text.index('_csrf') + 14
    csrf_token = login_get.text[index:login_get.text.index('"', index)]

    session = auth(csrf_token, login_get.cookies, email, password)
    if not session:
        logout(login_get.cookies)
        return (403, 'Invalid Clipper Credentials.')

    # Update cookies with logged in session
    cookies = login_get.cookies
    for cookie in session.cookies:
        cookies.set_cookie(cookie)

    card = get_baypass_card(session.text)
    if not card:
        logout(login_get.cookies)
        return (403, 'No BayPass found on Clipper account.')

    # Get history until there is no more left
    start_date = 'August 1, 2026'
    end_date = date.today().strftime('%B %-d, %Y')
    fetched_df = download_csv(csrf_token, login_get.cookies, start_date, end_date, card)
    dfs = [ fetched_df ]
    while len(fetched_df.index) == 100:
        end_date = fetched_df['START DATE/TIME'].iloc[99]
        end_date = months[end_date[:2]] + ' ' + end_date[3:5].lstrip('0') + ', ' + end_date[6:10]
        fetched_df = download_csv(csrf_token, login_get.cookies, start_date, end_date, card)
        dfs.append(fetched_df)

    logout(login_get.cookies)
    del login_get
    del card

    history_df = pd.concat(dfs)
    del dfs
    history_df = history_df.drop_duplicates(subset='TRIP ID')
    history_df = history_df.drop(columns='TRIP ID')
    # Start at oldest entry
    history_df = history_df.iloc[::-1]
    return history_df
