"""Common first names in India, for hiding names in ordinary sentences. No list is complete: see privacy.py."""

# Hidden in any case, because people often type without capital letters.
NAMES = set("""
aakash aarav aarti abdul abhay abhijeet abhishek aditi aditya afreen aftab ajay ajit akash akhil akshay alok amit amitabh amrita
anil anita anjali anjana anju ankit ankita ankur anushka aparna archana arjun arnav arpita arun aruna arvind ashish ashok ashwini
asif atul avinash ayaan ayesha azhar babita balaji balwinder bharti bhavna bhavya bhushan bilal chandan chetan chitra danish darshan
deepa deepali deepika devendra devika dhananjay dharmendra dilip dimple dinesh divya durga ekta faisal faizan farah farhan fatima
ganesh gaurav gauri geeta girish gopal govind gurpreet hardik harish harpreet harsh harsha harshad hemant hemlata himanshu imran
irfan ishaan ishita jagdish jasmeet jasprit jatin javed jayesh jitendra kailash kalpana kalyani kanchan karthik kartik kavya ketan khalid
kiran kirti komal krishna kriti kuldeep kunal lakshmi lalit lata laxmi madhav madhu madhuri mahesh mamta manish manisha manjeet manju
manoj manpreet maryam meena meenakshi megha mehul mohammad mohammed mohan mohit mohsin monika mukesh mustafa nagma naina nandini
narendra naresh nasreen naveen navneet neelam neeraj neetu neha nikhil nikita nilesh nisha nishant nitin nupur omkar pallavi pankaj
parveen parvati pawan payal pinky pradeep prakash pramod pranav prashant prateek pratibha praveen priti preeti prerna priya priyanka
puneet pushpa radha radhika raghav rahul rajat rajeev rajendra rajesh rajiv rajkumar rakesh rakhi ramesh rashid rashmi ravi ravindra reena
rehana rekha renu renuka ritesh ritika ritu riya rizwan rohan rohini rohit roshan rubina rukhsana rupali sachin sadhna sajid sakshi
salim salman sameer samir sandeep sangeeta sanjana sanjay sanjeev santosh sarita satish saurabh savita seema shabana shabnam shahid shahnaz
shailesh shalini shankar shashi sheetal shilpa shivani shobha shraddha shreya shruti shubham shweta shyam siddharth simran smita
smriti sneha sohail sonal sonali sonam sonia sudha sudhir sujata sukhwinder sumit sunil sunita suraj surbhi suresh surinder sushil sushma
swapnil swati tanvi tanya tarun tushar uday ujjwal uma umesh usha vaibhav vandana varsha varun vidya vikas vikram vikrant vinay vineet
vinod vipin vipul viraj virendra vishal vivek yash yasmin yogesh yusuf zainab zoya
""".split())  # fmt: skip

# Also everyday words, so hidden only with a capital letter: "Asha" but not "asha" (hope).
ALSO_WORDS = set("""
aman anand asha dev deepak jaya jyoti kajal kavita khushi manu maya mira naman pooja prem puja raj raja rani ram roshni sagar
sana sapna shanti shiv sita suman tara vijay john mary joseph thomas david peter george paul anthony rose sunny lucky bobby
""".split())  # fmt: skip

HINDI = set("""
अजय अनिल अनीता अमित अंजलि अर्जुन अशोक आरती इमरान कविता किरण कुणाल गणेश गीता दिनेश दीपक दीपा नरेश निशा नीतू नेहा पंकज पूजा प्रकाश प्रदीप
प्रिया प्रियंका फातिमा मनीष मनीषा मनोज महेश मीना मुकेश मोहन मोहित रवि राकेश राजेश राधा राहुल रमेश रीना रेखा रोहित संगीता संजय संतोष संदीप सचिन
सलमान सविता सीमा सुनील सुनीता सुरेश स्नेहा विकास विजय विनोद विशाल शबाना शालिनी श्वेता
""".split())  # fmt: skip
HINDI -= {"विकास", "प्रकाश", "संतोष", "किरण", "विजय", "कविता", "पूजा", "दीपक"}  # also everyday words, and Hindi has no capitals
