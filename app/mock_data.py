# mock data for tomorrow's visits
# 10 visits, 3 technicians, 4 people on waiting list

technicians = [
    {"id": "T1", "name": "Ramesh Kumar", "skill": "AC and fridge"},
    {"id": "T2", "name": "Suresh Yadav", "skill": "Washing machine and RO"},
    {"id": "T3", "name": "Imran Sheikh", "skill": "TV and geyser"},
]

# each technician has 4 slots in a day
all_slots = ["09:00", "11:00", "13:00", "15:00"]

visits = [
    {"visit_id": "V1", "customer": "Priya Sharma", "phone": "9000000001", "appliance": "AC", "technician_id": "T1", "slot": "09:00"},
    {"visit_id": "V2", "customer": "Amit Verma", "phone": "9000000002", "appliance": "Fridge", "technician_id": "T1", "slot": "11:00"},
    {"visit_id": "V3", "customer": "Sunita Devi", "phone": "9000000003", "appliance": "AC", "technician_id": "T1", "slot": "13:00"},
    {"visit_id": "V4", "customer": "Rahul Singh", "phone": "9000000004", "appliance": "Washing machine", "technician_id": "T2", "slot": "09:00"},
    {"visit_id": "V5", "customer": "Kavita Patel", "phone": "9000000005", "appliance": "RO purifier", "technician_id": "T2", "slot": "11:00"},
    {"visit_id": "V6", "customer": "Mohd Faizan", "phone": "9000000006", "appliance": "Washing machine", "technician_id": "T2", "slot": "13:00"},
    {"visit_id": "V7", "customer": "Anjali Gupta", "phone": "9000000007", "appliance": "TV", "technician_id": "T3", "slot": "09:00"},
    {"visit_id": "V8", "customer": "Vikash Kumar", "phone": "9000000008", "appliance": "Geyser", "technician_id": "T3", "slot": "11:00"},
    {"visit_id": "V9", "customer": "Neha Joshi", "phone": "9000000009", "appliance": "TV", "technician_id": "T3", "slot": "13:00"},
    {"visit_id": "V10", "customer": "Deepak Yadav", "phone": "9000000010", "appliance": "Fridge", "technician_id": "T1", "slot": "15:00"},
]

waiting_list = [
    {"customer": "Pooja Mishra", "phone": "9000000011", "appliance": "AC", "technician_id": "T1", "preferred_slot": "09:00"},
    {"customer": "Arjun Nair", "phone": "9000000012", "appliance": "Washing machine", "technician_id": "T2", "preferred_slot": "11:00"},
    {"customer": "Farah Khan", "phone": "9000000013", "appliance": "TV", "technician_id": "T3", "preferred_slot": "13:00"},
    {"customer": "Sanjay Gupta", "phone": "9000000014", "appliance": "Fridge", "technician_id": "T1", "preferred_slot": "15:00"},
]

# what each customer does on the call in the demo
# key = digit pressed, text = what they say after that
demo_responses = {
    "V1": {"key": "1", "text": "AC cooling nahi kar raha hai, ghar petrol pump ke paas hai, subah 9 baje aa jana"},
    "V2": {"key": "1", "text": "Fridge me awaaz aa rahi hai, landmark hai City Mall, 11 baje theek hai"},
    "V3": {"key": "2", "text": ""},
    "V4": {"key": "1", "text": "Washing machine ka drum nahi ghoom raha, school ke saamne wala ghar hai, 9 baje"},
    "V5": {"key": "3", "text": "RO se paani slow aa raha hai, bus stand ke paas, dopahar 1 baje aa sakte ho"},
    "V6": {"key": None, "text": ""},          # no answer
    "V7": {"key": "1", "text": "TV screen par line aa rahi hai, mandir ke bagal me ghar hai, 9 baje"},
    "V8": {"key": "1", "text": "Geyser garam nahi kar raha, railway station ke paas, 11 baje"},
    "V9": {"key": "2", "text": ""},
    "V10": {"key": "1", "text": "Fridge thanda nahi kar raha, hospital ke peeche, 3 baje"},
}
