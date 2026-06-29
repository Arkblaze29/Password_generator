import random
length = 12
lower_characters = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z']
upper_characters = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']
digit_characters = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
special_characters = ['!', '@', '#', '$', '%', '^', '&', '*']

def generate_password():
    password = ''.join(random.choice(lower_characters + upper_characters + digit_characters + special_characters) for i in range(length))
    return password

def password_strength_check(password):
    global password_strength 
    password_strength = False
    if len(password) < 12:
        return "Password is weak. It should be at least 12 characters long."

    has_lower = False
    for char in password:
        if char in lower_characters:
            has_lower = True
            break
    if not has_lower:
        return "Password is weak. It should contain at least one lowercase letter."

    has_upper = False
    for char in password:
        if char in upper_characters:
            has_upper = True
            break
    if not has_upper:
        return "Password is weak. It should contain at least one uppercase letter."

    has_digit = False
    for char in password:
        if char in digit_characters:
            has_digit = True
            break
    if not has_digit:
        return "Password is weak. It should contain at least one digit."

    has_special = False
    for char in password:
        if char in special_characters:
            has_special = True
            break
    if not has_special:
        return "Password is weak. It should contain at least one special character."

    password_strength = True
    return "Password is strong."

print("Welcome to Shang Wei's Password Generator!")
print("Here you are able to generate a strong password and check the strength of your password.")
choice1 = input("Would you like to generate a password or check the strength of your password? (Enter '1' to generate a password, '2' to check the strength of your password): ").strip()
if choice1 != "1" and choice1 != "2":
    print("Invalid input. Please enter '1' or '2'.")
elif choice1 == "1":
    print(generate_password())
elif choice1 == "2":
    password = input("Enter your password: ")
    print(password_strength_check(password))
    if password_strength != True:
        choice2 = input("Would you like to generate a stronger password? (Enter 'yes' or 'no'): ").strip().lower()
        if choice2 != "yes" and choice2 != "no":
            print("Invalid input. Please enter 'yes' or 'no'.")
        elif choice2 == "yes":
            print(generate_password())
        else:
            print("Thank you for using the password generator!")
