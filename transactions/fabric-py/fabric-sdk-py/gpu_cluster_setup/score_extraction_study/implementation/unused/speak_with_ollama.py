# this file is not actively being used


from ollama import chat
from ollama import ChatResponse


file = open('../benchmarks_source/cpu_list_clean.csv', 'r').read()
print(file)
response: ChatResponse = chat(model='ministral-3:3b', messages=[
  {
    'role': 'user',
    'content': 'I have the cpu intel i5-12450H and i need your help so that i can extract my score for this cpu out of this page. This is the csv with the benchmark list : ' + file,
  },
])
print(response['message']['content'])
# or access fields directly from the response object
print(response.message.content)
