# pull official base image
FROM python:3.10.13-slim

# set work directory
WORKDIR /usr/src/app

RUN apt-get update && apt-get install -y libpq-dev gcc

# install dependencies
RUN pip install --upgrade pip
COPY ./requirements.txt .
RUN pip install -r requirements.txt

ENV PORT=8000\
    OPENAI_API_KEY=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\
    GEMINI_API_KEY=AIzaSyDTfdZdYSzkl5IJhLscbnA5ZIMznWKN6lE\
    GOOGLE_APPLICATION_CREDENTIALS=.service_account/gq-kol-automate-54f744d766b4.json\
    FIREBASE_SERVICE_ACCOUNT_PATH=.service_account/firebase_service_account.json\
    MONGO_CONNECTION_STRING=mongodb+srv://surachet:7qUXSO3hTqaM8rcj@form-response.gsjrbfa.mongodb.net/?retryWrites=true&w=majority&appName=AtlasApp\
    ADD_EMP_CODE=GQxIM555!?\
    FORM_RESPONSE_GG_SHEET_URL=https://docs.google.com/spreadsheets/d/13rv3FSxPYX9b9UcfnnttStWnngQZs-si_Cyge-UonMI/edit#gid=0\
    FORM_RESPONSE_GG_SHEET_NAME=Sheet1\
    MESSAGE_TEMPLATE_GG_SHEET_URL=https://docs.google.com/spreadsheets/d/1TL52BE37fYK_xVq48PSchWc-9R1kSO2GLrTSy-eMz2c/edit#gid=1449499643\
    MESSAGE_TEMPLATE_GG_SHEET_NAME=message_template\
    RANDOM_REMINDER_GG_SHEET_NAME=random_reminder\
    FIREBASE_PROJECT_ID=gq-kol-automate\
    TEMPLATE_FILE_PATH=template.xlsx\
    FUNCTION_SHEET_NAME='Function call'\
    MESSAGE_TEMPLATE_SHEET_NAME='Message Template'\
    MAGE_PROJECT_NAME=gq_chatbot_mage\
    LINE_CHANNEL_ACCESS_TOKEN=E5SpQP0A5TzYXYBCjMYDUgwKoTt9iP9CEKhRHKp4riCRt3zIrvnbDDVeXCATtGG+4FqwCKa2/dM+Epud2YV2GyVOX8KaF45Zh2i0CPFcDspE8Na0EJa0yUMEiU6weBYTG26PlOyvWneeI/UVv2iNFwdB04t89/1O/w1cDnyilFU=\
    LINE_CHANNEL_SECRET=bc6fec4260aaff03e41be74ca573c362\
    USER_PROCESS_GG_SHEET_URL=https://docs.google.com/spreadsheets/d/1g0ZOI_rhvZKUSkq-0mIBb82KwtZ9UZB40l11BgjkpZQ/edit#gid=0\
    USER_PROCESS_GG_SHEET_NAME=Sheet1\
    CHAT_LOG_TABLE_NAME=line_chatbot_log\
    DEBUG_LOG_TABLE_NAME=line_chatbot_reply\
    USER_PROCESS_TABLE_NAME=user_process\
    USER_DETAILS_TABLE_NAME=line_user_details\
    ORDER_TABLE_NAME=order\
    FORM_RESPONSE_TABLE_NAME=form_responses\
    CAMPAIGN_DATA_TABLE_NAME=campaign_data\
    USER_VIDEO_TABLE_NAME=user_video


# Install ngrok
# RUN apt-get update && apt-get install -y wget unzip
# RUN wget -q -O /tmp/ngrok.zip https://bin.equinox.io/c/4VmDzA7iaHb/ngrok-stable-linux-amd64.zip && \
#     unzip /tmp/ngrok.zip -d /usr/local/bin && \
#     rm /tmp/ngrok.zip

# copy project
COPY . .

# COPY ngrok.yml /root/.ngrok2/ngrok.yml

CMD ["python", "main.py"]