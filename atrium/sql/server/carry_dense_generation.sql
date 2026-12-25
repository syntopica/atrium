-- A resident reader must see a number it has not seen before.
UPDATE main.dense_generation SET n = (SELECT n FROM old.dense_generation) + 1
