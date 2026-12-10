class TrainNode:
    def __init__(self, train):
        self.train = train
        self.key = int(train["number"])
        self.left = None
        self.right = None


class TrainBST:
    def __init__(self):
        self.root = None

    def insert(self, train):
        new_node = TrainNode(train)

        if self.root is None:
            self.root = new_node
        else:
            self._insert(self.root, new_node)

    def _insert(self, current, new_node):
        if new_node.key < current.key:
            if current.left is None:
                current.left = new_node
            else:
                self._insert(current.left, new_node)

        elif new_node.key > current.key:
            if current.right is None:
                current.right = new_node
            else:
                self._insert(current.right, new_node)

    def search(self, train_number):
        current = self.root
        train_number = int(train_number)

        while current:
            if train_number == current.key:
                return current.train
            elif train_number < current.key:
                current = current.left
            else:
                current = current.right

        return None

    def inorder(self):
        result = []
        self._inorder(self.root, result)
        return result

    def _inorder(self, node, result):
        if node:
            self._inorder(node.left, result)
            result.append(node.train)
            self._inorder(node.right, result)