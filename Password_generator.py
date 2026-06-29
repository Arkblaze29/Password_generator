import random
class Password_generator:
    def __init__(self, length=12):
        self.length = length
        self.lower_characters = ['a', 'b', 'c', 'd', 'e', 'f', 'g', 'h', 'i', 'j', 'k', 'l', 'm', 'n', 'o', 'p', 'q', 'r', 's', 't', 'u', 'v', 'w', 'x', 'y', 'z']
        self.upper_characters = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T', 'U', 'V', 'W', 'X', 'Y', 'Z']
        self.digit_characters = ['0', '1', '2', '3', '4', '5', '6', '7', '8', '9']
        self.special_characters = ['!', '@', '#', '$', '%', '^', '&', '*']

    def generate_password(self):
        password = ''.join(random.choice(self.lower_characters + self.upper_characters + self.digit_characters + self.special_characters) for i in range(self.length))
        return password
    
    def password_strength(self, password):
        length = len(password)
        if length < 12:
            return "Password is weak. It should be at least 12 characters long."
        has_lower = False
        for char in password:
            if char in self.lower_characters:
                has_lower = True
                break
        if not has_lower:
            return "Password is weak. It should contain at least one lowercase letter."
        has_upper = False
        for char in password:
            if char in self.upper_characters:
                has_upper = True
                break
        if not has_upper:
            return "Password is weak. It should contain at least one uppercase letter."
        has_digit = False
        for char in password:
            if char in self.digit_characters:
                has_digit = True
                break
        if not has_digit:
            return "Password is weak. It should contain at least one digit."
        has_special = False
        for char in password:
            if char in self.special_characters:
                has_special = True
                break
        if not has_special:
            return "Password is weak. It should contain at least one special character."
        return "Password is strong."       