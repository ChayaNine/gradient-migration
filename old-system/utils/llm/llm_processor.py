import os
import json
import pandas as pd
from dotenv import load_dotenv
import cachetools
from cachetools import TTLCache

from utils.user.user import User
from utils.llm.vertexai import VertexAI
from configs import TEMPLATE_FILE_PATH, FUNCTION_SHEET_NAME, BOT_NAME



class LLMProcessor():
    def __init__(self, user: User) -> None:
        self.user = user
        self.functions = self.choose_functions()
        self.function_name = ""
        self.function_args_str = "{}"
        self.llm_response_content = ""
        self.prompt_messages = ""


    def choose_functions(self):
        step = self.user.user_process.step
        functions = []
        if step in ["Parcel Preparation", "Event Parcel Preparation", "Form Editing Request", "Event Form Editing Request", "Tracking number Request", "Event Tracking number Request", "Video Review Link", "Event Video Review Link"]:
            if self.user.user_details.is_employee:
                functions = self.get_function_calling(step=step)
            else:
                if step in ["Parcel Preparation", "Event Parcel Preparation"]:
                    functions = self.get_function_calling()
        else:
            if self.user.user_details.is_user:
                functions = self.get_function_calling(step=step)

        return functions


    # @cachetools.cached(TTLCache(maxsize=100, ttl=300))
    def get_function_calling(self, step: str = ""):
        df = pd.read_excel(TEMPLATE_FILE_PATH, sheet_name=FUNCTION_SHEET_NAME)
        df.fillna("", inplace=True)

        df = df[(df["step"] == "") | (df["step"] == step)] if step not in ["Parcel Preparation", "Form Editing Request", "Event Form Editing Request"] else df[(df["name"] == "other") | (df["step"] == step)]

        df["parameters"] = df["type"].apply(lambda x: {"type": x} if x != "" else {"type": "object"})
        df["parameters"] = df.apply(lambda x: {**x["parameters"], "properties": json.loads(f'{{{x["properties"]}}}')}, axis=1)
        df["required"] = df["required"].apply(lambda x: json.loads(x) if x != "" else [])
        df["parameters"] = df.apply(lambda x: {**x["parameters"], "required": x["required"]}, axis=1)

        func_col = ["name", "description", "parameters"]
        function_calling = df[func_col].to_dict(orient="records")

        return function_calling


    def get_prompt(self):
        step = self.user.user_process.step

        step_description = {
            "Awaiting Submission": "This is the first step of the process. The bot will ask the user to submit the form.",
            "Event Awaiting Submission": "This is the first step of the process. The bot will ask the user to submit the form.",
            "Form Confirmation": "This step is when user has submitted the form and the bot will confirm the submission. note that when user reply with ครับ, ค่ะ, ค่า is the same as yes. Note that user can ",
            "Event Form Confirmation": "This step is when user has submitted the form and the bot will confirm the submission. note that when user reply with ครับ, ค่ะ, ค่า is the same as yes. Note that user can ",
            "Parcel Dispatched": "This step is when the parcel has been dispatched. The bot will ask the user to confirm that the parcel has been received. When the user send a acknowledge message is not the parcel arrival for example โอเคครับ, รับทราบครับ, รับทราบค่ะ, รับทราบค่า, ได้เลยครับ, ถูกต้องครับ do not consider as the parcel arrival.",
            "Event Parcel Dispatched": "This step is when the parcel has been dispatched. The bot will ask the user to confirm that the parcel has been received. When the user send a acknowledge message is not the parcel arrival for example โอเคครับ, รับทราบครับ, รับทราบค่ะ, รับทราบค่า, ได้เลยครับ, ถูกต้องครับ do not consider as the parcel arrival.",
            "Video Creation": "This step is when the bot will ask the user to confirm the video creation. User must reply with a video link to finish this process.",
        }
        prompt = """You are a part of a chatbot system for help a maketing team of Apparel product to catch the process of influencer in affiliate program. There are several FAQ and process that the chatbot can help the user.
The process is divided into several steps with fill a form for request a product through make a video and add a product to their social media cart.
Your task is to find the most related function/topic from the user input. You will received user input in Thai or English word/phrase/content from the chat.
You need to consider user input and their in-dept intention and selected the most relevant function for the user input from the list below.\n"""
        current_step_text = "" if step in ["","-"] else f"When the current step is {step}\n" + step_description.get(step, "")
        functions = json.dumps(self.functions, indent=2, ensure_ascii=False)

        prompt += current_step_text
        prompt += functions


        prompt += """Each element in the list is a function that you can call contains
1. "name" which is the function name do not use this one as a factor to select a function
2. "description" which is a description of each functions, understand and consider this one for select this function
3. "parameters" which is a details of the parameters that the function requires.
in the parameters there are "properties" which is a list of parameters that the function requires and "required" which is a list of required parameters for the function.""" + """
return the function name and the parameters that the function requires in the following json format:
{
    "function": "function_name",
    "parameters": {"parameter1": "value1", "parameter2": "value2"},
    "reason": "reason why you choose this function in detail",
    "intention": "intention of the user input in detail",
}
When there is no function that is relevant to the user input, return the following json format:
{
    "function": "other",
    "parameters": {},
    "reason": "reason why you choose this function in detail",
    "intention": "intention of the user input in detail",
}
Remember that
- the user input is a text from the chat, it can be in Thai or English, if it's Thai, you need to translate to English before.
- consider the language and understand the user intention.
- user input can be a word, phrase, or content if user just tell/talk/inform/declarative sentence return "other" function.
- you can only call the function that is in the list above.
- return only in JSON format do not return in other format.
- you must not return the empty string or None.
User input:"""
        prompt += self.user.user_message_text
        return prompt


    def check_faq(self, user_input, function_description):
        llm = VertexAI()

        if len(function_description) == 0:
            return True
        else:
            functions_description = function_description[0]

        prompt = """You are language expert. Your task is to check that the user input is related to the topic or not from given User input and Topic description. If it is related to the function, you should return 1, otherwise 0.
    User input: {}
    Topic description: {}""".format(user_input, functions_description)

        response = llm.run_prompt(prompt).text.strip()

        if response == "1":
            return True
        else:
            return False


    def calling_function(self, functions: list = None):
        if functions is None:
            functions = self.functions

        if len(functions) == 0 or functions is None:
            return

        vertexai = VertexAI()
        prompt = self.get_prompt()

        response = vertexai.run_prompt(prompt)
        output = response.text
        print("output", output)

        if output == "":
            output = """{
                "function": "other",
                "parameters": {},
                "reason": "No function is relevant to the user input",
                "intention": "No intention",
            }"""

        output = "{" + output.split("{", 1)[-1].rsplit("}", 1)[0] + "}"

        if " True" in output:
            output = output.replace(" True", " true")
        if " False" in output:
            output = output.replace(" False", " false")


        try:
            output = json.loads(output)
        except:
            output = {
                "function": "other",
                "parameters": {},
                "reason": "Error json.loads()",
                "intention": "No intention",
            }

        if output["function"] in [f["name"] for f in self.get_function_calling()] and output["function"] != "other":
            function_description = [f for f in functions if f["name"] == output["function"]]
            if not self.check_faq(self.user.user_message_text, function_description):
                output = {
                    "function": "other",
                    "parameters": {},
                    "reason": "The function is not related to the user input",
                    "intention": "No intention",
                }

        self.function_name = output.get("function", "other")
        self.function_args_str = json.dumps(output.get("parameters", {}))
        return self


    def handle_other(self, user: User = None):
        return
        if user is None:
            user = self.user

        llm = ChatOpenAI(
            temperature=0,
            model_name="gpt-3.5-turbo",
            request_timeout=30,
            )

        prompt = user.user_message_text

        if user.user_process.step in ["Form Confirmation", "Event Form Confirmation"]:
            template = """You are a helpful assistant for classify user input if they're variations of ok such as โอเค, ok, ok ka. Return "True" if the user's input is a variation of ok, otherwise return "False". Do not write any other text.
User input: {text}"""
            self.prompt_messages = template.format(text=prompt)
            prompt_template = PromptTemplate(input_variables=["text"], template=template)
            llm_chain = LLMChain(llm=llm, prompt=prompt_template)
            response_content = llm_chain.run(text=prompt)
            if response_content == "True":
                self.function_name = "form_confirmation"
                self.function_args_str = json.dumps({"form_confirm": "correct"})
                self.llm_response_content = ""
        elif user.user_process.step in ["Parcel Preparation", "Event Parcel Preparation"]:
            self.function_name = ""

        if self.function_name == "other":
            llm = OpenAI(
                temperature=0,
                model_name="gpt-4",
                request_timeout=120)

            template = f"""You are a female influencer recruiter name {BOT_NAME} (call yourself {BOT_NAME} not ฉัน/ผม) """ + f""" chating with the infulencer via line. You're form GQ apparel which is a Tech apparel company selling various appreal products such as Shirt, Ankle pants with water reflective fabric.
Currently you're inviting the influencer(User) for cooperate with your company by affiliate program.
Only response with Thai language, be friendly like chat with your friend but not too close, do not imply many information if the question is not asking for details just reply a short text, and not hallucinate.
Consider given user message history in form of User: <text>, Chatbot: <text> (left is the newset) and question, provide a response.
Only reply text do not reply like {BOT_NAME}: (reply text) or Chatbot: (reply text)""" + """
Question: {text}"""
            self.prompt_messages = template.format(text=prompt)
            prompt_template = PromptTemplate(input_variables=["text"], template=template)
            llm_chain = LLMChain(llm=llm, prompt=prompt_template)
            self.llm_response_content = llm_chain.run(text=prompt)