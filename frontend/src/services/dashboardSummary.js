export function countActiveRiskTiles(board) {
  return (board?.tiles ?? []).filter((tile) => tile.active).length;
}
