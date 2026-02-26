export type ClothingSize = 'XS' | 'S' | 'M' | 'L' | 'XL' | '2XL';
export type ClothingMaterial = '니트' | '면' | '폴리에스터' | '린넨' | '데님' | '울';
export type ClothingCategory = '티셔츠' | '니트' | '셔츠' | '후드';

export interface Clothing {
	id: string;
	name: string;
	category: ClothingCategory;
	imageUrl: string;
	overlayImageUrl: string;
	sizes: ClothingSize[];
	materials: ClothingMaterial[];
	color: string;
	price: number;
}
