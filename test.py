#class in python

class Pet:
  def __init__(self, name, species):
    self.name = name
    self.species = species

  def introduce(self):
    print(f"hello , my name is {self.name}")



dog = Pet("jorge", "dog")

print(dog.introduce())

dog.name = "max"

print(dog.introduce())