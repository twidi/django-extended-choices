"""Tests for the class syntax of ``extended_choices`` (``extended_choices.declarative``)."""

import types
import unittest
from collections import OrderedDict
from copy import copy, deepcopy
from decimal import Decimal

from django.conf import settings

if not settings.configured:
    settings.configure(DATABASE_ENGINE='sqlite3')

from extended_choices.choices import AutoChoices, Choices  # noqa: E402
from extended_choices.declarative import Choice, ChoicesClass, Subset  # noqa: E402
from extended_choices.helpers import ChoiceEntry  # noqa: E402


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


class AccessTestCase(unittest.TestCase):

    def test_iteration_length_and_membership(self):
        self.assertEqual(list(STATES), [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])
        self.assertEqual(len(STATES), 3)
        self.assertIn(1, STATES)
        self.assertNotIn(4, STATES)

    def test_item_access(self):
        self.assertEqual(STATES[0], (1, 'Online'))
        self.assertEqual(STATES['ONLINE'], 1)
        for key in ('MISSING', 'constants', 'for_value'):
            with self.subTest(key=key), self.assertRaises(KeyError):
                STATES[key]

    def test_bool_repr_hash_and_equality(self):
        class Empty(ChoicesClass):
            pass
        self.assertIs(bool(Empty), True)
        self.assertTrue(repr(STATES).startswith("<class '"))
        self.assertEqual(hash(STATES), hash(STATES))
        self.assertNotEqual(STATES, ((1, 'Online'), (2, 'Draft'), (3, 'Offline')))
        self.assertEqual(STATES.as_choices, [(1, 'Online'), (2, 'Draft'), (3, 'Offline')])
        self.assertEqual(STATES.choices, ((1, 'Online'), (2, 'Draft'), (3, 'Offline')))
        self.assertNotEqual(STATES.choices, list(STATES))

    def test_properties(self):
        self.assertIsInstance(STATES.as_choices, Choices)
        self.assertIs(STATES.as_choices, STATES.__dict__['_internal_choices'])
        self.assertEqual([e.constant for e in STATES.entries], ['ONLINE', 'DRAFT', 'OFFLINE'])
        self.assertEqual(list(STATES.constants), ['ONLINE', 'DRAFT', 'OFFLINE'])
        self.assertEqual(list(STATES.values), [1, 2, 3])
        self.assertEqual(list(STATES.displays), ['Online', 'Draft', 'Offline'])
        self.assertEqual(STATES.subsets, [])

    def test_for_and_has_methods(self):
        self.assertEqual(STATES.for_constant('ONLINE').value, 1)
        self.assertEqual(STATES.for_value(2).constant, 'DRAFT')
        self.assertEqual(STATES.for_display('Offline').icon, 'off')
        self.assertTrue(STATES.has_constant('ONLINE'))
        self.assertFalse(STATES.has_constant('MISSING'))
        self.assertTrue(STATES.has_value(3))
        self.assertFalse(STATES.has_value(9))
        self.assertTrue(STATES.has_display('Draft'))
        with self.assertRaises(KeyError):
            STATES.for_value(9)

    def test_extract_subset_is_not_saved(self):
        subset = STATES.extract_subset('ONLINE', 'DRAFT')
        self.assertIsInstance(subset, Choices)
        self.assertEqual(list(subset), [(1, 'Online'), (2, 'Draft')])
        self.assertEqual(STATES.subsets, [])

    def test_copy_returns_the_class(self):
        self.assertIs(copy(STATES), STATES)
        self.assertIs(deepcopy(STATES), STATES)

    def test_base_class_api(self):
        self.assertEqual(list(ChoicesClass), [])
        self.assertEqual(len(ChoicesClass), 0)

    def test_class_methods_in_body_use_the_api(self):
        class WithMethod(ChoicesClass):
            A = Choice(1, 'a')
            B = Choice(2, 'b')

            @classmethod
            def first_only(cls) -> Choices:
                return cls.extract_subset('A')

            @classmethod
            def first_value(cls) -> int:
                return cls.A
        self.assertEqual(list(WithMethod.first_only()), [(1, 'a')])
        self.assertEqual(WithMethod.first_value(), 1)


def upper(constant: str) -> str:
    return constant.upper()


class ConfigurationTestCase(unittest.TestCase):

    def test_automatic_values_and_displays(self):
        class Auto(ChoicesClass):
            CHAOTIC_GOOD = Choice()
            BAD = Choice(10)
            GOOD = Choice(display='Yeah')
        self.assertEqual(Auto.CHAOTIC_GOOD, 'chaotic_good')
        self.assertEqual(Auto.for_constant('CHAOTIC_GOOD').display, 'Chaotic good')
        self.assertEqual(Auto.for_constant('BAD').display, 'Bad')
        self.assertEqual(Auto.GOOD, 'good')
        self.assertEqual(Auto.for_constant('GOOD').display, 'Yeah')

    def test_custom_transforms_are_used_and_inherited(self):
        class Custom(ChoicesClass):
            value_transform = staticmethod(upper)

            @staticmethod
            def display_transform(constant: str) -> str:
                return constant.title()

            FOO_BAR = Choice()

        class Child(Custom):
            BAZ = Choice()
        self.assertEqual(Custom.FOO_BAR, 'FOO_BAR')
        self.assertEqual(Custom.for_constant('FOO_BAR').display, 'Foo_Bar')
        self.assertEqual(Child.BAZ, 'BAZ')

    def test_dict_class(self):
        class Ordered(ChoicesClass):
            dict_class = OrderedDict
            A = Choice(1, 'a')
        for mapping in (Ordered.constants, Ordered.values, Ordered.displays):
            self.assertIsInstance(mapping, OrderedDict)
        self.assertIs(type(STATES.constants), dict)

    def test_choices_class(self):
        class MyEntry(ChoiceEntry):
            pass

        class MyChoices(Choices):
            ChoiceEntryClass = MyEntry

        class Custom(ChoicesClass):
            choices_class = MyChoices
            A = Choice(1, 'a')
        self.assertIsInstance(Custom.as_choices, MyChoices)
        self.assertIsInstance(Custom.for_constant('A'), MyEntry)

    def test_auto_choices_as_choices_class_keeps_the_given_values(self):
        class WithAuto(ChoicesClass):
            choices_class = AutoChoices
            A = Choice(1, 'x')
            B = Choice()
        self.assertEqual(WithAuto.A, 1)
        self.assertEqual(WithAuto.for_constant('A').display, 'x')
        self.assertEqual(WithAuto.B, 'b')
        self.assertIs(type(WithAuto.constants), dict)

    def test_value_that_cannot_be_subclassed(self):
        with self.assertRaises(TypeError):
            class Bad(ChoicesClass):
                A = Choice(False)

    def test_display_that_is_not_hashable(self):
        with self.assertRaises(TypeError):
            class Bad(ChoicesClass):
                A = Choice(1, {'a': 1})

    def test_attribute_that_cannot_be_set(self):
        with self.assertRaises(ValueError):
            class Bad(ChoicesClass):
                A = Choice(1, 'a', real=2)

    def test_method_names_as_attributes_hide_the_methods(self):
        class Hiding(ChoicesClass):
            A = Choice('a', 'A', upper='x')
        self.assertEqual(Hiding.A.upper, 'x')

    def test_non_ascii_names_and_other_value_types(self):
        class Various(ChoicesClass):
            ÉTÉ = Choice(1.5, 'Été')
            PRIX = Choice(Decimal('2.5'), 'Prix')
        self.assertEqual(Various.ÉTÉ, 1.5)
        self.assertIsInstance(Various.ÉTÉ, float)
        self.assertEqual(Various.for_constant('ÉTÉ').display, 'Été')
        self.assertEqual(Various.PRIX, Decimal('2.5'))
        self.assertEqual(Various.for_value(Decimal('2.5')).constant, 'PRIX')


class WITH_SUBSETS(ChoicesClass):
    ONLINE = Choice(1, 'Online')
    DRAFT = Choice(2, 'Draft')
    OFFLINE = Choice(3, 'Offline')
    NOT_ONLINE = Subset(DRAFT, OFFLINE)
    BY_NAME = Subset('OFFLINE', 'ONLINE')


PLAIN = Choices(('A', 1, 'a'))
PLAIN_OTHER_VALUE = Choices(('A', 5, 'a'))


class SubsetTestCase(unittest.TestCase):

    def test_subsets_are_choices(self):
        self.assertIsInstance(WITH_SUBSETS.NOT_ONLINE, Choices)
        self.assertEqual(list(WITH_SUBSETS.NOT_ONLINE), [(2, 'Draft'), (3, 'Offline')])
        self.assertEqual(list(WITH_SUBSETS.BY_NAME), [(3, 'Offline'), (1, 'Online')])
        self.assertEqual(WITH_SUBSETS.subsets, ['NOT_ONLINE', 'BY_NAME'])
        self.assertIs(WITH_SUBSETS['NOT_ONLINE'], WITH_SUBSETS.NOT_ONLINE)
        self.assertIs(WITH_SUBSETS.NOT_ONLINE.entries[0], WITH_SUBSETS.for_constant('DRAFT'))

    def test_subsets_are_not_mutable(self):
        with self.assertRaises(RuntimeError):
            WITH_SUBSETS.NOT_ONLINE.add_choices(('X', 9, 'x'))

    def test_arguments_from_wrapped_values_and_constants(self):
        class FromWrappers(ChoicesClass):
            A = Choice(1, 'a')
            BY_VALUE = Subset(PLAIN.A)
            BY_CONSTANT = Subset(PLAIN.for_constant('A').constant)
            BY_CONSTANTS = Subset(*PLAIN.constants)
        for name in ('BY_VALUE', 'BY_CONSTANT', 'BY_CONSTANTS'):
            self.assertEqual(list(getattr(FromWrappers, name)), [(1, 'a')])

    def test_wrong_arguments(self):
        cases = [
            (TypeError, lambda: Subset(PLAIN.A.display)),       # a display
            (ValueError, lambda: Subset(PLAIN_OTHER_VALUE.A)),  # another value
            (ValueError, lambda: Subset('MISSING')),            # unknown constant
            (TypeError, lambda: Subset(1.5)),                   # wrong type
        ]
        for exception, make_subset in cases:
            with self.subTest(exception=exception), self.assertRaises(exception):
                types.new_class('Bad', (ChoicesClass,), exec_body=lambda ns: ns.update(
                    A=Choice(1, 'a'), S=make_subset()))

    def test_choice_of_another_class(self):
        other = Choice(9, 'nine')

        class Other(ChoicesClass):
            A = other
        with self.assertRaises(ValueError):
            class Bad(ChoicesClass):
                A = Choice(1, 'a')
                S = Subset(other)

    def test_names_are_exported(self):
        import extended_choices
        self.assertIs(extended_choices.Subset, Subset)
        self.assertIn('Subset', extended_choices.__all__)


if __name__ == '__main__':
    unittest.main()
