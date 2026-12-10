from train_bst import TrainBST

bst = TrainBST()

trains = [
    {"number": "12627", "name": "Karnataka Express"},
    {"number": "16526", "name": "Kanyakumari Express"},
    {"number": "12028", "name": "Chennai Shatabdi"}
]

# Insert trains
for train in trains:
    bst.insert(train)

# Display trains in ascending order
print("Trains in Ascending Order:")

for train in bst.inorder():
    print(train["number"], "-", train["name"])

# Search train
print("\nSearching for Train 12627:")

result = bst.search(12627)

if result:
    print("Train Found:", result["name"])
else:
    print("Train Not Found")