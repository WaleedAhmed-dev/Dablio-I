from flask import Flask, request, render_template, session, redirect, url_for
import re
import pandas as pd
import os
import uuid

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret')

# create a server-side cache directory for pickled data
BASE_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(BASE_DIR, 'data_cache')
os.makedirs(DATA_DIR, exist_ok=True)
app.config['DATA_DIR'] = DATA_DIR
import time


def css_ts():
    try:
        css_path = os.path.join(BASE_DIR, 'static', 'style.css')
        return int(os.path.getmtime(css_path))
    except Exception:
        return int(time.time())
# ...existing code...

@app.route('/')
def index():
    return render_template('index.html', ts=css_ts())

@app.route('/process', methods=['GET', 'POST'])
def preprocess():
    if request.method == 'POST':
        if 'file' not in request.files:
            return "No file uploaded"
    
        file = request.files['file']
    
        if file.filename == '':
            return "No file selected"
    
        # Read the file content
        try:
            data = file.read().decode('utf-8')
            data = data.replace('\u202f', ' ')  
            pattern = r'\d{1,2}/\d{1,2}/\d{1,2},\s\d{1,2}:\d{2}(?:\s[AP]M)?\s-\s'
            messeges = re.split(pattern, data)[1:]
            date = re.findall(pattern, data)
            
            if not messeges or not date:
                return "No valid WhatsApp messages found in the file. Please check the file format."
            
            df = pd.DataFrame({'date': date, 'user_messeges': messeges})
        
            users = []
            messeges_clean = []
            pat = r'([\w\W]+?):\s'
            
            for i in df['user_messeges']:
                entry = re.split(pat, i)
                if len(entry) >= 3 and entry[1:]:
                    users.append(entry[1])
                    messeges_clean.append(entry[2])
                else:
                    users.append('notification')
                    messeges_clean.append(entry[0])
            
            df['users'] = users
            df['messeges'] = messeges_clean
            df.drop('user_messeges', axis=1, inplace=True)
            df['messeges'] = df['messeges'].str.rstrip('\n')
            df['date'] = (df['date'].astype(str).str.replace(r'\s-\s$', '', regex=True))
            df['date'] = pd.to_datetime(df['date'], errors='coerce')
            df['year'] = df['date'].dt.year
            df['month'] = df['date'].dt.month_name()
            df['day'] = df['date'].dt.day
            df['hour'] = df['date'].dt.hour
            df['minutes'] = df['date'].dt.minute
            df['datetime'] = pd.to_datetime(
                df['year'].astype(str) + '-' +
                df['month'].astype(str) + '-' +
                df['day'].astype(str) + ' ' +
                df['hour'].astype(str) + ':' +
                df['minutes'].astype(str)
            )
            unwanted = [
                'Media omitted',
                '<Media omitted>',
                'This message was deleted',
                ''
            ]

            df = df[~df['messeges'].isin(unwanted)]
            
            if 'date' in df.columns:
                df = df.drop('date', axis=1)
            
            user_list = df['users'].unique().tolist()
            if 'notification' in user_list:
                user_list.remove('notification')
            user_list.sort()
            user_list.insert(0, 'Overall')
        
            # remove previous cached file if present
            old_path = session.get('df_path')
            if old_path and os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

            # Store DataFrame as a pickle on disk; keep only path in session
            file_name = f"{uuid.uuid4().hex}.pkl"
            file_path = os.path.join(app.config['DATA_DIR'], file_name)
            df.to_pickle(file_path)
            session['df_path'] = file_path
            
            print("Data stored on disk; path saved in session")  # Debug print
            print(f"Session keys: {session.keys()}")  # Debug print
            
            # Render the selector page; no messages yet (frontend expects `messeges` variable)
            return render_template('process.html', users=user_list, messeges=[], mes_count=0, user='', start_date='', end_date='', ts=css_ts())
        
        except Exception as e:
            return f"Error processing file: {str(e)}"

    else:  # GET request
        return render_template('index.html', ts=css_ts())

@app.route('/helper', methods=['GET', 'POST'])
def helper():
    print(f"Session keys in helper: {session.keys()}")  # Debug print

    if 'df_path' not in session:
        return "No data found. Please upload a file first."

    try:
        df_path = session['df_path']
        if not os.path.exists(df_path):
            return "Stored data missing on server. Please upload again."
        df = pd.read_pickle(df_path)

        # POST: store small result in session and redirect (PRG pattern)
        if request.method == 'POST':
            user = request.form.get('selected_user')
            start_date = request.form.get('start_date')
            end_date = request.form.get('end_date')
            if not user:
                return redirect(url_for('index'))

            # filter by user
            if user == 'Overall':
                temp = df.copy()
            else:
                temp = df[df['users'] == user].copy()

            # apply datetime filters if provided
            try:
                if start_date:
                    start_dt = pd.to_datetime(start_date)
                    temp = temp[temp['datetime'] >= start_dt]
                if end_date:
                    end_dt = pd.to_datetime(end_date)
                    temp = temp[temp['datetime'] <= end_dt]
            except Exception:
                # ignore parse errors and treat as no filter
                pass

            mes_count = int(temp.shape[0])

            session['last_user'] = user
            session['last_mes_count'] = mes_count
            session['last_start'] = start_date or ''
            session['last_end'] = end_date or ''
            return redirect(url_for('results'))

        # GET: render results if present, otherwise show process page
        last_user = session.get('last_user')
        last_mes_count = session.get('last_mes_count')
        last_start = session.get('last_start', '')
        last_end = session.get('last_end', '')
        if last_user is None or last_mes_count is None:
            return redirect(url_for('index'))

        # prepare messages and user list to re-render the page
        if last_user == 'Overall':
            temp = df.copy()
        else:
            temp = df[df['users'] == last_user].copy()

        try:
            if last_start:
                temp = temp[temp['datetime'] >= pd.to_datetime(last_start)]
            if last_end:
                temp = temp[temp['datetime'] <= pd.to_datetime(last_end)]
        except Exception:
            pass

        # prepare messages with their datetimes as strings for template
        mes_list = temp['messeges'].astype(str).tolist()
        dt_list = temp['datetime'].dt.strftime('%Y-%m-%d %H:%M').astype(str).tolist()
        messeges = [{'datetime': dt, 'messege': m} for dt, m in zip(dt_list, mes_list)]

        user_list = df['users'].unique().tolist()
        if 'notification' in user_list:
            user_list.remove('notification')
        user_list.sort()
        user_list.insert(0, 'Overall')

        return render_template('process.html', mes_count=last_mes_count, messeges=messeges, user=last_user, users=user_list, start_date=last_start, end_date=last_end, ts=css_ts())

    except Exception as e:
        return f"Error processing data: {str(e)}"


@app.route('/results')
def results():
    # Dedicated GET route to display last result (safe to refresh/back)
    if 'df_path' not in session:
        return "No data found. Please upload a file first."
    try:
        df_path = session['df_path']
        if not os.path.exists(df_path):
            return "Stored data missing on server. Please upload again."
        df = pd.read_pickle(df_path)

        last_user = session.get('last_user')
        last_mes_count = session.get('last_mes_count')
        last_start = session.get('last_start', '')
        last_end = session.get('last_end', '')
        if last_user is None or last_mes_count is None:
            return redirect(url_for('index'))

        # prepare filtered messages
        if last_user == 'Overall':
            temp = df.copy()
        else:
            temp = df[df['users'] == last_user].copy()

        try:
            if last_start:
                temp = temp[temp['datetime'] >= pd.to_datetime(last_start)]
            if last_end:
                temp = temp[temp['datetime'] <= pd.to_datetime(last_end)]
        except Exception:
            pass

        # prepare messages with their datetimes as strings for template
        mes_list = temp['messeges'].astype(str).tolist()
        dt_list = temp['datetime'].dt.strftime('%Y-%m-%d %H:%M').astype(str).tolist()
        messeges = [{'datetime': dt, 'messege': m} for dt, m in zip(dt_list, mes_list)]

        user_list = df['users'].unique().tolist()
        if 'notification' in user_list:
            user_list.remove('notification')
        user_list.sort()
        user_list.insert(0, 'Overall')

        return render_template('process.html', mes_count=last_mes_count, messeges=messeges, user=last_user, users=user_list, start_date=last_start, end_date=last_end, ts=css_ts())
    except Exception as e:
        return f"Error processing data: {str(e)}"


if __name__ == '__main__':
    debug_mode = os.environ.get('FLASK_DEBUG', 'false').lower() in ('1', 'true', 'yes')
    app.run(debug=debug_mode, host='0.0.0.0')
# ...existing code...