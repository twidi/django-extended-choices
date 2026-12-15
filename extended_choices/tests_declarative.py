"""Tests for the class syntax of ``extended_choices`` (``extended_choices.declarative``)."""

import unittest

from django.conf import settings

if not settings.configured:
    settings.configure(DATABASE_ENGINE='sqlite3')

from extended_choices.choices import Choices  # noqa: E402
from extended_choices.declarative import Choice, ChoicesClass  # noqa: E402


class STATES(ChoicesClass):
    ONLINE = Choice(1, 'Online')
    DRAFT = Choice(2, 'Draft')
    OFFLINE = Choice(3, 'Offline', icon='off')


class DeclarationTestCase(unittest.TestCase):

    def test_constants_return_the_values(self):
        internal = STATES.__dict__['_internal_choices']
        self.assertEqual(STATES.ONLINE, 1)
        self.assertEqual(STATES.ONLINE.constant, 'ONLINE')
        self.assertEqual(STATES.ONLINE.display, 'Online')
        self.assertEqual(STATES.OFFLINE.icon, 'off')
        self.assertIs(STATES.ONLINE, internal.for_constant('ONLINE').value)

    def test_entries_keep_the_declaration_order(self):
        self.assertEqual(list(STATES.__dict__['_internal_choices']),
                         [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])

    def test_attributes_are_none_without_additional_attributes(self):
        internal = STATES.__dict__['_internal_choices']
        self.assertIsNone(internal.for_constant('ONLINE').attributes)
        self.assertEqual(internal.for_constant('OFFLINE').attributes, {'icon': 'off'})

    def test_internal_choices_is_not_mutable(self):
        with self.assertRaises(RuntimeError):
            STATES.__dict__['_internal_choices'].add_choices(('X', 9, 'x'))

    def test_none_value_is_refused(self):
        with self.assertRaises(ValueError):
            Choice(None)

    def test_reserved_attribute_names_are_refused(self):
        for name in ('constant', 'choice', 'attributes', 'choice_entry', 'original_value',
                     'creator_type', '_private', 'count', 'index', 'ChoiceAttributeMixin'):
            with self.subTest(name=name), self.assertRaises(ValueError):
                Choice(1, 'x', **{name: 'y'})

    def test_choices_class_cannot_be_instantiated(self):
        with self.assertRaisesRegex(TypeError, 'cannot be instantiated'):
            STATES()

    def test_base_class_has_an_empty_internal_choices(self):
        internal = ChoicesClass.__dict__['_internal_choices']
        self.assertIsInstance(internal, Choices)
        self.assertEqual(len(internal), 0)
        self.assertIs(ChoicesClass.do_not_call_in_templates, True)
        self.assertIs(ChoicesClass.mutable, True)
        self.assertIs(ChoicesClass.dict_class, dict)
        self.assertIs(ChoicesClass.choices_class, Choices)

    def test_names_are_exported(self):
        import extended_choices
        self.assertIs(extended_choices.ChoicesClass, ChoicesClass)
        self.assertIs(extended_choices.Choice, Choice)
        self.assertIn('ChoicesClass', extended_choices.__all__)
        self.assertIn('Choice', extended_choices.__all__)


if __name__ == '__main__':
    unittest.main()
