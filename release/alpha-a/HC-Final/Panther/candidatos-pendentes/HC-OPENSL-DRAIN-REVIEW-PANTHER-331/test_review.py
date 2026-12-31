import unittest
import review

class ReviewTests(unittest.TestCase):
    def test_pins_and_model(self):
        r=review.verify()
        self.assertFalse(r["runtime_verified"])
        self.assertFalse(r["os329_guarded"]["witnesses"])
        self.assertEqual(set(r["os329_unguarded"]["witnesses"]),{"use_after_free","enqueue_after_destroy"})
    def test_recursive_owner(self):
        lock=review.RecursiveLock()
        self.assertTrue(lock.take("A"))
        self.assertTrue(lock.take("A"))
        self.assertFalse(lock.take("B"))
        lock.release("A");lock.release("A")
        self.assertTrue(lock.take("B"))
    def test_wait_graph(self):
        self.assertFalse(review.cycle_in({"A":["B"],"B":[]}))
        self.assertTrue(review.cycle_in({"A":["B"],"B":["A"]}))
    def test_assumptions_are_explicit(self):
        s=review.scenarios()
        self.assertEqual(s["ordinary_capture"]["outcome"],"drained")
        self.assertEqual(s["reentrant_finish"]["outcome"],"conditional_invalid_access")
        self.assertEqual(s["restart"]["outcome"],"conditional_stale_generation")

if __name__=="__main__":unittest.main()
