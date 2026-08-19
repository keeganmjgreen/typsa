# Store

Use the [`SimpleStore`](#components.store.SimpleStore) class to represent an energy store with unlimited power capacity and given energy capacity ([`e_nom`](#components.store.SimpleStore.e_nom)), in order to optimize its active power over time ([`StoreOptimizationDynamicResults.p`](#components.store.StoreBaseDynamicResults.p)).

Use the [`ExtendableStore`](#components.store.ExtendableStore) class to represent a hypothetical store with an energy capacity that is flexible, in order to also optimize the energy capacity ([`ExtendableStoreOptimizationStaticResults.e_nom_opt`](#components.store.ExtendableStoreOptimizationStaticResults.e_nom_opt)).

## API Reference

[`SimpleStore`](#components.store.SimpleStore) and [`ExtendableStore`](#components.store.ExtendableStore) both inherit from the [`BaseStore`](#components.store.BaseStore) parent class.

::: components.store
    options:
      inherited_members: false
      members_order: source
      show_labels: false
      show_root_toc_entry: false
      show_signature_annotations: true
      show_source: false
      members:
        - BaseStore
        - SimpleStore
        - ExtendableStore
        - ExtendableStoreOptimizationStaticResults
        - StoreBaseDynamicResults
        - StoreOptimizationDynamicResults
        - StorePfDynamicResults
        - StoreNonlinearPfDynamicResults
